#!/usr/bin/env python3
"""Doc cac phan boi do trong file FDD Excel. Chi dung thu vien chuan cua Python.

  read_red.py list <file>               dem so cho boi do cua tung sheet
  read_red.py read <file> <ten sheet>   in chi tiet cac cho boi do

Nhan biet: chu do ca o, chu do mot phan o, nen do, text box va khung ve mau do.
Khong doc duoc: mau do nam trong hinh anh, mau tu conditional formatting.
"""
import argparse
import colorsys
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

from read_fdd import NS, load_rels, load_shared_strings, load_sheets, cell_value

M = "{%s}" % NS["m"]
A = "{%s}" % NS["a"]
XDR = "{%s}" % NS["xdr"]
THEME_ORDER = ["lt1", "dk1", "lt2", "dk2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"]
SCHEME_ALIAS = {"bg1": "lt1", "tx1": "dk1", "bg2": "lt2", "tx2": "dk2"}
INDEXED_RED = {2: "FF0000", 10: "FF0000", 16: "800000", 29: "FF8080", 37: "800000", 45: "FF99CC"}


def is_red(rgb, fill=False):
    if not rgb or len(rgb) < 6:
        return False
    red, green, blue = (int(rgb[-6:][i:i + 2], 16) / 255 for i in (0, 2, 4))
    hue, light, sat = colorsys.rgb_to_hls(red, green, blue)
    hue *= 360
    return (hue <= 12 or hue >= 345) and sat >= 0.4 and 0.2 <= light <= (0.94 if fill else 0.75)


def tinted(rgb, tint):
    if not tint:
        return rgb
    hue, light, sat = colorsys.rgb_to_hls(*(int(rgb[i:i + 2], 16) / 255 for i in (0, 2, 4)))
    light = light * (1 + tint) if tint < 0 else light * (1 - tint) + tint
    return "".join("%02X" % round(v * 255) for v in colorsys.hls_to_rgb(hue, min(max(light, 0), 1), sat))


class Book:
    def __init__(self, zf):
        self.zf = zf
        self.sheets = load_sheets(zf)
        self.shared = load_shared_strings(zf)
        self.shared_nodes = []
        if "xl/sharedStrings.xml" in zf.namelist():
            self.shared_nodes = ET.fromstring(zf.read("xl/sharedStrings.xml")).findall("m:si", NS)
        self.theme = self.load_theme()
        self.load_styles()

    def load_theme(self):
        theme = {}
        for kind, path in load_rels(self.zf, "xl/workbook.xml").values():
            if kind == "theme":
                scheme = ET.fromstring(self.zf.read(path)).find(".//a:clrScheme", NS)
                for node in scheme if scheme is not None else []:
                    color = node[0]
                    theme[node.tag.split("}")[1]] = color.get("lastClr") or color.get("val")
        return theme

    def color(self, node):
        """Doi the mau cua Excel thanh RRGGBB."""
        if node is None:
            return None
        if node.get("rgb"):
            return node.get("rgb")[-6:]
        if node.get("theme") is not None:
            index = int(node.get("theme"))
            base = self.theme.get(THEME_ORDER[index]) if index < len(THEME_ORDER) else None
            return tinted(base, float(node.get("tint", 0))) if base else None
        if node.get("indexed") is not None:
            return INDEXED_RED.get(int(node.get("indexed")))
        return None

    def load_styles(self):
        root = ET.fromstring(self.zf.read("xl/styles.xml"))
        fonts = [(is_red(self.color(f.find("m:color", NS))), self.is_on(f.find("m:strike", NS)))
                 for f in root.findall("m:fonts/m:font", NS)]
        fills = []
        for fill in root.findall("m:fills/m:fill", NS):
            pattern = fill.find("m:patternFill", NS)
            solid = pattern is not None and pattern.get("patternType") not in (None, "none")
            fills.append(solid and is_red(self.color(pattern.find("m:fgColor", NS)), fill=True))
        self.styles = []
        for xf in root.findall("m:cellXfs/m:xf", NS):
            font = fonts[int(xf.get("fontId", 0))] if fonts else (False, False)
            self.styles.append({"font": font[0], "strike": font[1], "fill": fills[int(xf.get("fillId", 0))] if fills else False})

    @staticmethod
    def is_on(node):
        return node is not None and node.get("val", "1") not in ("0", "false")

    def runs(self, cell, style):
        """Tach noi dung o thanh [(chu, do, gach ngang)]."""
        node = None
        if cell.get("t") == "s":
            value = cell.find("m:v", NS)
            node = self.shared_nodes[int(value.text)] if value is not None and value.text else None
        elif cell.get("t") == "inlineStr":
            node = cell.find("m:is", NS)
        if node is None or node.find("m:r", NS) is None:
            value = cell_value(cell, self.shared)
            return [(str(value), style["font"], style["strike"])] if value not in (None, "") else []
        result = []
        for run in node.findall("m:r", NS):
            text = "".join(t.text or "" for t in run.findall("m:t", NS))
            props = run.find("m:rPr", NS)
            if props is None:
                result.append((text, style["font"], style["strike"]))
            else:
                result.append((text, is_red(self.color(props.find("m:color", NS))), self.is_on(props.find("m:strike", NS))))
        return [r for r in result if r[0]]


def split_ref(ref):
    letters, digits = re.match(r"([A-Z]+)(\d+)", ref).groups()
    column = 0
    for char in letters:
        column = column * 26 + ord(char) - 64
    return column, int(digits)


def column_name(index):
    name = ""
    while index:
        index, rest = divmod(index - 1, 26)
        name = chr(65 + rest) + name
    return name


def marked(runs):
    out = ""
    for text, red, strike in runs:
        piece = "[[%s]]" % text if red and text.strip() else text
        out += "~~%s~~" % piece if strike and text.strip() else piece
    return out.replace("]][[", "").replace("\r", "").replace("\n", " / ")


def red_cells(book, sheet):
    root = ET.fromstring(book.zf.read(sheet["path"]))
    merges = [item.get("ref") for item in root.iter(M + "mergeCell")]
    anchors, inside = {}, set()
    for ref in merges:
        if ":" not in ref:
            continue
        (c1, r1), (c2, r2) = (split_ref(p) for p in ref.split(":"))
        anchors["%s%d" % (column_name(c1), r1)] = ref
        if (c2 - c1 + 1) * (r2 - r1 + 1) <= 20000:
            inside |= {"%s%d" % (column_name(c), r) for c in range(c1, c2 + 1) for r in range(r1, r2 + 1)}
    inside -= set(anchors)

    found, empty = [], []
    for row in root.iter(M + "row"):
        context, hits = [], []
        for cell in row.findall("m:c", NS):
            ref = cell.get("r")
            index = int(cell.get("s", 0))
            style = book.styles[index] if index < len(book.styles) else {"font": False, "strike": False, "fill": False}
            runs = book.runs(cell, style)
            if not runs:
                if style["fill"] and ref not in inside:
                    empty.append(anchors.get(ref, ref))
                continue
            context.append("%s=%s" % (ref, "".join(r[0] for r in runs).replace("\n", " / ")))
            red = [r for r in runs if r[1] and r[0].strip()]
            visible = [r for r in runs if r[0].strip()]
            kinds = []
            if red:
                kinds.append("chu do ca o" if len(red) == len(visible) else "chu do mot phan")
            if style["fill"]:
                kinds.append("nen do")
            if kinds:
                hits.append({
                    "cell": anchors.get(ref, ref),
                    "kind": kinds,
                    "text": marked(runs),
                    "strike": any(r[2] for r in visible),
                })
        if hits:
            found.append({"row": int(row.get("r")), "hidden": row.get("hidden") == "1", "red": hits, "full_row": " | ".join(context)})
    return found, empty, root.find("m:conditionalFormatting", NS) is not None


def red_shapes(book, sheet):
    def drawing_red(node, fill=False):
        if node is None:
            return False
        for item in node.iter():
            name = item.tag.split("}")[1]
            if name == "srgbClr" and is_red(item.get("val"), fill):
                return True
            if name == "schemeClr" and is_red(book.theme.get(SCHEME_ALIAS.get(item.get("val"), item.get("val"))), fill):
                return True
        return False

    shapes = []
    for kind, path in load_rels(book.zf, sheet["path"]).values():
        if kind != "drawing":
            continue
        for anchor in ET.fromstring(book.zf.read(path)):
            start = anchor.find("xdr:from", NS)
            ref = "?" if start is None else "%s%d" % (
                column_name(int(start.find("xdr:col", NS).text) + 1), int(start.find("xdr:row", NS).text) + 1)
            for shape in list(anchor.iter(XDR + "sp")) + list(anchor.iter(XDR + "cxnSp")):
                props = shape.find("xdr:spPr", NS)
                text, red_text = "", False
                for para in shape.iter(A + "p"):
                    for run in para.iter(A + "r"):
                        value = "".join(t.text or "" for t in run.iter(A + "t"))
                        red = drawing_red(run.find("a:rPr/a:solidFill", NS))
                        red_text = red_text or (red and bool(value.strip()))
                        text += "[[%s]]" % value if red and value.strip() else value
                    text += " / "
                line = drawing_red(props.find("a:ln/a:solidFill", NS)) if props is not None else False
                fill = drawing_red(props.find("a:solidFill", NS), True) if props is not None else False
                kinds = [n for n, ok in (("chu do", red_text), ("vien do", line), ("nen do", fill)) if ok]
                if kinds:
                    shapes.append({"near_cell": ref, "kind": kinds, "text": text.strip(" /").replace("]][[", "")})
    return shapes


def collect(book, sheet):
    rows, empty, conditional = red_cells(book, sheet)
    images = 0
    for kind, path in load_rels(book.zf, sheet["path"]).values():
        if kind == "drawing":
            images += sum(1 for k, _ in load_rels(book.zf, path).values() if k == "image")
    return {"rows": rows, "shapes": red_shapes(book, sheet), "empty_red_cells": empty,
            "images": images, "conditional_formatting": conditional}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list").add_argument("file")
    read = sub.add_parser("read")
    read.add_argument("file")
    read.add_argument("sheet")
    args = parser.parse_args()

    try:
        with zipfile.ZipFile(args.file) as zf:
            book = Book(zf)
            if args.command == "list":
                result = []
                for sheet in book.sheets:
                    data = collect(book, sheet)
                    result.append({"name": sheet["name"], "state": sheet["state"],
                                   "red_cells": sum(len(r["red"]) for r in data["rows"]),
                                   "red_shapes": len(data["shapes"]), "images": data["images"]})
            else:
                sheet = next((s for s in book.sheets if s["name"] == args.sheet), None)
                if sheet is None:
                    sys.exit("Khong tim thay sheet %r. Cac sheet hien co: %s" % (args.sheet, [s["name"] for s in book.sheets]))
                result = dict(sheet=sheet["name"], note="[[...]] la chu do, ~~...~~ la chu gach ngang", **collect(book, sheet))
    except (OSError, zipfile.BadZipFile, KeyError, ET.ParseError) as err:
        sys.exit("Khong doc duoc file %s: %s" % (args.file, err))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
