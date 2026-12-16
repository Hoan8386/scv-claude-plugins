#!/usr/bin/env python3
"""Quet va chep code cua mot task ClickUp tu Sandbox sang Production.
Chi dung thu vien chuan cua Python.

  move_task.py scan <link hoac ma ClickUp> <thu muc SB> <thu muc PROD>
  move_task.py copy <thu muc SB> <thu muc PROD> <file> [<file> ...]

scan chi doc, khong sua gi. copy chi tao file chua co o PROD, khong ghi de.
<file> la duong dan tinh tu goc du an, vi du src/FileCabinet/SuiteScripts/Eph/cs/scv_cs_check.js
"""
import argparse
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys

TEXT_EXT = (".js", ".json", ".xml", ".html", ".htm", ".css", ".ftl", ".txt", ".csv")
CABINET = "src/FileCabinet"
SCAN_DIR = CABINET + "/SuiteScripts"
BULK_COMMIT = 15
TASK_LINK = re.compile(r"app\.clickup\.com/t/(?:\d+/)?([A-Za-z0-9-]+)")
HISTORY = re.compile(r"^\s*\*?\s*(\d{1,2}\s+[A-Za-z]{3,9}\.?\s+\d{4}\b.*\S)")
CUSTOM_ID = re.compile(
    r"\b(?:custbody|custcol|custentity|custitem|custevent|custrecord|customrecord|customlist"
    r"|custscript|customscript|customdeploy|customsearch|custworkflow|customworkflow|customtransaction|customform)\w*")
HARD_CODE = re.compile(
    r"app\.netsuite\.com|\b\d{6,8}[_-]sb\d|sandbox|compid|\banyof\b.*\d|internalid.*\d"
    r"|\b(?:ID|id)\s*:\s*[\"']?\d+|(?:===?|!==?)\s*[\"']?\d{2,}", re.I)


def task_code(text):
    found = TASK_LINK.search(text)
    code = found.group(1) if found else text.strip().split("?")[0].rstrip("/").rsplit("/", 1)[-1]
    if not re.fullmatch(r"[A-Za-z0-9-]{5,}", code):
        sys.exit("Link hoac ma ClickUp khong hop le: %s" % text)
    return code


def find_project(folder):
    """Nhan thu muc goc du an hoac thu muc cha cua no."""
    folder = os.path.abspath(folder)
    if not os.path.isdir(folder):
        sys.exit("Khong tim thay thu muc: %s" % folder)
    found = []
    for base, dirs, files in os.walk(folder):
        depth = os.path.relpath(base, folder).count(os.sep) + (base != folder)
        if "suitecloud.config.js" in files:
            found.append(base)
            dirs[:] = []
        elif depth >= 3:
            dirs[:] = []
        else:
            dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "src")]
    if len(found) != 1:
        sys.exit("Can dung 1 du an SuiteCloud trong %s, tim thay: %s" % (folder, found or "khong co"))
    return found[0]


def read(root, rel):
    path = os.path.join(root, *rel.split("/"))
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as handle:
        return handle.read()


def text(root, rel):
    data = read(root, rel)
    return None if data is None else data.decode("utf-8-sig", "replace").replace("\r\n", "\n")


def git(root, *args):
    try:
        run = subprocess.run(["git", "-c", "core.quotepath=false", "-C", root] + list(args),
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except OSError:
        return None
    return run.stdout.decode("utf-8", "replace") if run.returncode == 0 else None


def project_info(root):
    manifest = text(root, "src/manifest.xml") or ""
    name = re.search(r"<projectname>(.*?)</projectname>", manifest)
    auth = re.search(r'"defaultAuthId"\s*:\s*"(.*?)"', text(root, "project.json") or "")
    last = git(root, "log", "-1", "--format=%h %ad %s", "--date=short")
    dirty = git(root, "status", "--porcelain")
    return {
        "root": root,
        "projectname": name.group(1) if name else None,
        "authId": auth.group(1) if auth else None,
        "last_commit": last.strip() if last else None,
        "uncommitted": dirty.splitlines() if dirty is not None else "khong doc duoc git",
    }


def strip_comments(code):
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.S)
    return re.sub(r"(?<![:\"'\\])//[^\n]*", "", code)


def local_imports(rel, code):
    """Module noi bo trong define/require, tra ve duong dan tinh tu goc du an."""
    deps = []
    for block in re.findall(r"\b(?:define|require)\s*\(\s*(?:[\"'][^\"']+[\"']\s*,\s*)?\[(.*?)\]", strip_comments(code), re.S):
        for name in re.findall(r"[\"']([^\"']+)[\"']", block):
            if name.startswith("."):
                path = posixpath.normpath(posixpath.join(posixpath.dirname(rel), name))
            elif name.startswith(("/SuiteScripts/", "SuiteScripts/")):
                path = posixpath.join(CABINET, name.lstrip("/"))
            else:
                continue
            path = path if posixpath.splitext(path)[1] else path + ".js"
            if path not in deps:
                deps.append(path)
    return deps


def compare(sb_root, prod_root, rel):
    sb, prod = text(sb_root, rel), text(prod_root, rel)
    if sb is None:
        return "khong co o SB"
    if prod is None:
        return "chua co o PROD"
    return "giong nhau" if sb.rstrip() == prod.rstrip() else "khac nhau"


def history(content, code):
    rows = []
    for line in (content or "").split("\n")[:120]:
        found = HISTORY.match(line)
        if found:
            rows.append({"line": re.sub(r"\s+", " ", found.group(1)), "this_task": code in line})
    return rows


def task_commits(root, code):
    out = {}
    for args in (["-i", "--fixed-strings", "--grep=" + code], ["-G" + re.escape(code)]):
        log = git(root, "log", "--format=@%h|%ad|%s", "--date=short", "--name-only", *args, "--", SCAN_DIR) or ""
        current = None
        for line in log.splitlines():
            if line.startswith("@"):
                sha, date, subject = line[1:].split("|", 2)
                current = out.setdefault(sha, {"commit": sha, "date": date, "subject": subject, "files": []})
            elif line.strip() and current is not None and line not in current["files"]:
                current["files"].append(line)
    return list(out.values())


def cmd_scan(args):
    code = task_code(args.task)
    sb_root, prod_root = find_project(args.sb), find_project(args.prod)
    if os.path.realpath(sb_root) == os.path.realpath(prod_root):
        sys.exit("SB va PROD dang la cung mot thu muc.")

    marker = re.compile(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(code))
    by_code = []
    for base, dirs, files in os.walk(os.path.join(sb_root, *SCAN_DIR.split("/"))):
        dirs[:] = [d for d in dirs if d not in ("node_modules", ".attributes")]
        for name in files:
            if name.lower().endswith(TEXT_EXT):
                rel = os.path.relpath(os.path.join(base, name), sb_root).replace(os.sep, "/")
                if marker.search(text(sb_root, rel)):
                    by_code.append(rel)

    commits = task_commits(sb_root, code)
    by_commit = []
    for commit in commits:
        commit["bulk"] = len(commit["files"]) > BULK_COMMIT
        if not commit["bulk"]:
            by_commit += [f for f in commit["files"] if f not in by_commit]
    paths = sorted(set(by_code) | set(by_commit))

    files = []
    for rel in paths:
        sb, prod = text(sb_root, rel), text(prod_root, rel)
        row = {
            "file": rel,
            "found_by": (["ma task trong file"] if rel in by_code else []) + (["commit cua task"] if rel in by_commit else []),
            "status": compare(sb_root, prod_root, rel),
        }
        if sb is not None:
            kind = re.search(r"@NScriptType\s+(\w+)", sb)
            row["script_type"] = kind.group(1) if kind else None
            row["sb_history"] = history(sb, code)
            row["prod_history"] = history(prod, code)
            row["other_tasks_in_sb"] = sorted({c for c in TASK_LINK.findall(sb)} - {code})
            row["sb_commits"] = (git(sb_root, "log", "-12", "--format=%h %ad %s", "--date=short", "--", rel) or "").splitlines()
            row["custom_ids"] = sorted(set(CUSTOM_ID.findall(strip_comments(sb))))
            row["check_hard_code"] = ["%d: %s" % (i, l.strip()[:160]) for i, l in enumerate(sb.split("\n"), 1) if HARD_CODE.search(l)][:15]
        for side, root in (("sb", sb_root), ("prod", prod_root)):
            if (git(root, "status", "--porcelain", "--", rel) or "").strip():
                row[side + "_uncommitted"] = True
        files.append(row)

    deps, seen, queue = [], set(paths), [(rel, dep) for rel in paths if rel.endswith(".js")
                                         for dep in local_imports(rel, text(sb_root, rel) or "")]
    while queue:
        parent, rel = queue.pop(0)
        if rel in seen:
            continue
        seen.add(rel)
        status = compare(sb_root, prod_root, rel)
        if status != "giong nhau":
            deps.append({"file": rel, "used_by": parent, "status": status})
        queue += [(rel, dep) for dep in local_imports(rel, text(sb_root, rel) or "")]

    print(json.dumps({
        "task": code,
        "sb": project_info(sb_root),
        "prod": project_info(prod_root),
        "commits": [dict(c, files=len(c["files"])) for c in commits],
        "files": files,
        "dependencies_not_identical": deps,
    }, ensure_ascii=False, indent=2))


def cmd_copy(args):
    sb_root, prod_root = find_project(args.sb), find_project(args.prod)
    plan = []
    for rel in args.files:
        rel = posixpath.normpath(rel.replace("\\", "/"))
        if not rel.startswith(CABINET + "/"):
            sys.exit("Chi chep file trong %s: %s" % (CABINET, rel))
        source = os.path.join(sb_root, *rel.split("/"))
        target = os.path.join(prod_root, *rel.split("/"))
        if not os.path.isfile(source):
            sys.exit("Khong co o SB: %s" % rel)
        if os.path.exists(target):
            sys.exit("Da co o PROD, khong ghi de: %s" % rel)
        plan.append((rel, source, target))
    for rel, source, target in plan:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(source, target)
        print("Da chep: %s" % rel)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("scan")
    scan.add_argument("task")
    scan.add_argument("sb")
    scan.add_argument("prod")
    scan.set_defaults(run=cmd_scan)
    copy = sub.add_parser("copy")
    copy.add_argument("sb")
    copy.add_argument("prod")
    copy.add_argument("files", nargs="+")
    copy.set_defaults(run=cmd_copy)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
