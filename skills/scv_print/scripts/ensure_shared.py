"""Bổ sung các file dùng chung của chức năng in còn thiếu vào dự án.

Cách dùng:
    python ensure_shared.py check <ROOT>
    python ensure_shared.py apply <ROOT>

ROOT là thư mục dự án ngay dưới SuiteScripts, ví dụ .../SuiteScripts/Nkn.
File đã tồn tại luôn được giữ nguyên.
"""
import argparse
import json
import re
import sys
from pathlib import Path

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"
FOLDER_ROOT_PLACEHOLDER = b"__SCV_FOLDER_ROOT__"
FILE_WITH_FOLDER_ROOT = "cons/scv_cons_file.js"
NOTES = {
    "cons/scv_cons_subsidiary.js": "Records mới chỉ có Company: thêm subsidiary của dự án trước khi dùng trong validatePrint.",
    "cons/scv_cons_role.js": "Kiểm tra lại danh sách role của dự án.",
    "ue/scv_ue_button.js": "Chưa có màn hình nào: cần tạo script record và deploy lên từng record type.",
    "sl/scv_sl_print.js": "Cần tạo script record customscript_scv_sl_print và deployment customdeploy_scv_sl_print.",
}


def resolve_root(raw_root):
    root = Path(raw_root).resolve()
    if root.parent.name != "SuiteScripts":
        raise ValueError(f"ROOT phải nằm ngay dưới thư mục SuiteScripts: {root}")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", root.name):
        raise ValueError(f"Tên thư mục ROOT không hợp lệ: {root.name}")
    return root


def list_templates():
    paths = [path for path in TEMPLATE_DIR.rglob("*") if path.is_file()]
    if not paths:
        raise ValueError(f"Không tìm thấy template trong {TEMPLATE_DIR}")
    return sorted(path.relative_to(TEMPLATE_DIR).as_posix() for path in paths)


def read_template(rel_path, folder_root):
    content = (TEMPLATE_DIR / rel_path).read_bytes()
    if rel_path == FILE_WITH_FOLDER_ROOT:
        content = content.replace(FOLDER_ROOT_PLACEHOLDER, folder_root.encode("ascii"))
    return content


def copy_missing(root, missing):
    created = []
    for rel_path in missing:
        dest = root / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            # Chế độ "xb" báo lỗi nếu file đã có, nên không thể ghi đè.
            with open(dest, "xb") as handle:
                handle.write(read_template(rel_path, root.name))
        except FileExistsError:
            continue
        created.append(rel_path)
    return created


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "apply"])
    parser.add_argument("root")
    args = parser.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    try:
        root = resolve_root(args.root)
        templates = list_templates()
    except ValueError as err:
        print(f"Lỗi: {err}", file=sys.stderr)
        return 1

    missing = [rel_path for rel_path in templates if not (root / rel_path).exists()]
    changed = copy_missing(root, missing) if args.action == "apply" else missing

    print(json.dumps({
        "root": str(root),
        "folder_root": root.name,
        "total": len(templates),
        "existing": len(templates) - len(missing),
        "created" if args.action == "apply" else "missing": changed,
        "notes": {rel_path: NOTES[rel_path] for rel_path in changed if rel_path in NOTES},
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
