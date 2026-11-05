#!/usr/bin/env python3
"""Doc file FDD Excel (.xlsx, .xlsm). Chi dung thu vien chuan cua Python.

  read_fdd.py list <file>
  read_fdd.py read <file> <ten sheet> [--out <thu muc xuat hinh>]
"""
import argparse
import json
import os
import posixpath
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "pr": "http://schemas.openxmlformats.org/package/2006/relationships",
    "xdr": "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
}
R_ID = "{%s}id" % NS["r"]
R_EMBED = "{%s}embed" % NS["r"]


def load_rels(zf, part):
    """Tra ve {rId: (kieu, duong dan trong zip)} cua mot part."""
    folder, name = posixpath.split(part)
    rels_path = posixpath.join(folder, "_rels", name + ".rels")
    if rels_path not in zf.namelist():
        return {}
    rels = {}
    for rel in ET.fromstring(zf.read(rels_path)).findall("pr:Relationship", NS):
        target = rel.get("Target")
        if rel.get("TargetMode") == "External":
            continue
        path = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(folder, target))
        rels[rel.get("Id")] = (rel.get("Type").rsplit("/", 1)[-1], path)
    return rels


def text_of(node):
    return "".join(t.text or "" for t in node.iter("{%s}t" % NS["m"]))


def load_sheets(zf):
    rels = load_rels(zf, "xl/workbook.xml")
    root = ET.fromstring(zf.read("xl/workbook.xml"))
    return [
        {
            "name": sheet.get("name"),
            "state": sheet.get("state", "visible"),
            "path": rels[sheet.get(R_ID)][1],
        }
        for sheet in root.find("m:sheets", NS)
    ]


def load_shared_strings(zf):
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    return [text_of(si) for si in ET.fromstring(zf.read("xl/sharedStrings.xml")).findall("m:si", NS)]


def cell_value(cell, shared):
    kind = cell.get("t")
    if kind == "inlineStr":
        return text_of(cell)
    value = cell.find("m:v", NS)
    if value is None or value.text is None:
        return None
    if kind == "s":
        return shared[int(value.text)]
    if kind == "b":
        return "TRUE" if value.text == "1" else "FALSE"
    if kind in (None, "n"):
        return re.sub(r"\.0$", "", value.text)
    return value.text


def read_rows(zf, sheet, shared):
    rows = []
    for row in ET.fromstring(zf.read(sheet["path"])).iter("{%s}row" % NS["m"]):
        cells = []
        for cell in row.findall("m:c", NS):
            value = cell_value(cell, shared)
            if value not in (None, ""):
                cells.append("%s=%s" % (cell.get("r"), str(value).replace("\n", " / ")))
        if cells:
            rows.append(" | ".join(cells))
    return rows


def read_comments(zf, sheet):
    comments = []
    for kind, path in load_rels(zf, sheet["path"]).values():
        if kind == "comments":
            for item in ET.fromstring(zf.read(path)).iter("{%s}comment" % NS["m"]):
                comments.append("%s: %s" % (item.get("ref"), text_of(item)))
    return comments


def read_drawing(zf, sheet, out_dir=None):
    """Tra ve (text box, hinh). Chi ghi hinh ra dia khi co out_dir."""
    texts, images = [], []
    prefix = re.sub(r"[^A-Za-z0-9_-]+", "_", sheet["name"])
    for kind, path in load_rels(zf, sheet["path"]).values():
        if kind != "drawing":
            continue
        rels = load_rels(zf, path)
        root = ET.fromstring(zf.read(path))
        for shape in root.iter("{%s}sp" % NS["xdr"]):
            content = "".join(t.text or "" for t in shape.iter("{%s}t" % NS["a"])).strip()
            if content:
                texts.append(content)
        for blip in root.iter("{%s}blip" % NS["a"]):
            rel = rels.get(blip.get(R_EMBED))
            if not rel:
                continue
            ext = posixpath.splitext(rel[1])[1].lower()
            if out_dir:
                target = os.path.join(out_dir, "%s_%02d%s" % (prefix, len(images) + 1, ext))
                with open(target, "wb") as handle:
                    handle.write(zf.read(rel[1]))
                images.append(target)
            else:
                images.append(rel[1])
    return texts, images


def cmd_list(zf):
    result = []
    for sheet in load_sheets(zf):
        texts, images = read_drawing(zf, sheet)
        result.append({"name": sheet["name"], "state": sheet["state"], "images": len(images), "textboxes": len(texts)})
    print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_read(zf, name, out_dir):
    sheets = load_sheets(zf)
    sheet = next((s for s in sheets if s["name"] == name), None)
    if sheet is None:
        sys.exit("Khong tim thay sheet %r. Cac sheet hien co: %s" % (name, [s["name"] for s in sheets]))
    out_dir = out_dir or tempfile.mkdtemp(prefix="scv_fdd_")
    os.makedirs(out_dir, exist_ok=True)

    print("# Sheet: %s (%s)" % (sheet["name"], sheet["state"]))
    print("\n## Cells")
    print("\n".join(read_rows(zf, sheet, load_shared_strings(zf))) or "(trong)")
    comments = read_comments(zf, sheet)
    if comments:
        print("\n## Comments")
        print("\n".join(comments))
    texts, images = read_drawing(zf, sheet, out_dir)
    if texts:
        print("\n## Text boxes")
        print("\n".join(texts))
    if images:
        print("\n## Images")
        print("\n".join(images))
        if any(path.lower().endswith((".emf", ".wmf")) for path in images):
            print("Luu y: hinh EMF/WMF co the khong xem truc tiep duoc, hay nho nguoi dung xuat sang PNG.")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list").add_argument("file")
    read = sub.add_parser("read")
    read.add_argument("file")
    read.add_argument("sheet")
    read.add_argument("--out")
    args = parser.parse_args()

    try:
        with zipfile.ZipFile(args.file) as zf:
            if args.command == "list":
                cmd_list(zf)
            else:
                cmd_read(zf, args.sheet, args.out)
    except (OSError, zipfile.BadZipFile, KeyError, ET.ParseError) as err:
        sys.exit("Khong doc duoc file %s: %s" % (args.file, err))


if __name__ == "__main__":
    main()
