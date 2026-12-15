# -*- coding: utf-8 -*-
"""把技能打成自包含 zip（含 MANIFEST + 校验）。

    python pack_skill.py demms-report
    python pack_skill.py demms-report math-typesetting
    python pack_skill.py demms-report --out <输出目录>

规则见各技能 SKILL.md 的「打包与分发」一节。
"""
import argparse
import hashlib
import io
import os
import re
import sys
import zipfile

SKILLS_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def _default_out():
    env = os.environ.get("KIT_OUT")
    if env:
        return env
    if os.name == "nt":
        d = os.path.join(os.environ.get("USERPROFILE", os.path.expanduser("~")), "Desktop")
    else:
        d = os.path.join(os.path.expanduser("~"), "Desktop")
    return d if os.path.isdir(d) else os.path.expanduser("~")


DESKTOP = _default_out()

EXCLUDE_DIRS = {"__pycache__", ".git", ".idea", ".vscode", "tmp"}
EXCLUDE_EXT = {".pyc", ".pyo", ".tmp", ".log", ".bak"}
EXCLUDE_NAME = {".DS_Store", "Thumbs.db"}


def walk_files(root):
    out = []
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if d not in EXCLUDE_DIRS)
        for f in sorted(fn):
            if f in EXCLUDE_NAME or os.path.splitext(f)[1].lower() in EXCLUDE_EXT:
                continue
            full = os.path.join(dp, f)
            if os.path.islink(full):
                continue
            out.append(full)
    return out


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def frontmatter_name(skill_dir):
    p = os.path.join(skill_dir, "SKILL.md")
    if not os.path.isfile(p):
        return None
    t = io.open(p, encoding="utf-8", errors="replace").read()
    m = re.search(r"^name:\s*(\S+)", t, re.M)
    return m.group(1) if m else None


def check_links(skill_dir, files):
    """SKILL.md 里提到的 references/ 与 scripts/ 文件是否都在。"""
    p = os.path.join(skill_dir, "SKILL.md")
    t = io.open(p, encoding="utf-8", errors="replace").read()
    rel = {os.path.relpath(f, skill_dir).replace(os.sep, "/") for f in files}
    missing = []
    for m in re.finditer(r"`((?:references|scripts|assets)/[^`\s]+)`", t):
        if m.group(1) not in rel:
            missing.append(m.group(1))
    return missing


def pack(name, out_dir):
    skill_dir = os.path.join(SKILLS_ROOT, name)
    if not os.path.isdir(skill_dir):
        print("  !! 技能不存在:", skill_dir)
        return None

    files = walk_files(skill_dir)
    fm = frontmatter_name(skill_dir)
    if fm != name:
        print("  !! frontmatter name(%s) 与目录名(%s) 不一致" % (fm, name))
        return None

    missing = check_links(skill_dir, files)
    if missing:
        print("  !! SKILL.md 引用但文件缺失:", ", ".join(missing))
        return None

    total = sum(os.path.getsize(f) for f in files)
    stamp = __import__("datetime").date.today().strftime("%Y%m%d")
    vp = os.path.join(skill_dir, "VERSION")
    ver = io.open(vp, encoding="utf-8", errors="replace").read().strip() if os.path.isfile(vp) else ""
    zip_path = os.path.join(out_dir, "%s-%s.zip" % (name, stamp))

    lines = [
        "# MANIFEST  %s" % name,
        "# packed: %s" % stamp,
        "# version: %s" % (ver or "-"),
        "# files: %d   bytes: %d" % (len(files), total),
        "# 安装: 解压到 ~/.codex/skills/（或 ~/.claude/skills/）下，确认目录名与 SKILL.md 的 name 一致",
        "",
    ]
    for f in files:
        r = os.path.relpath(f, skill_dir).replace(os.sep, "/")
        lines.append("%s  %10d  %s" % (sha256(f), os.path.getsize(f), r))
    lines.append("# 技能: %s  版本: %s  打包日期: %s" % (name, ver or "-", stamp))
    manifest = "\n".join(lines) + "\n"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        z.writestr("%s/MANIFEST.txt" % name, manifest.encode("utf-8"))
        for f in files:
            r = os.path.relpath(f, skill_dir).replace(os.sep, "/")
            z.write(f, "%s/%s" % (name, r), compress_type=zipfile.ZIP_DEFLATED)

    with zipfile.ZipFile(zip_path) as z:
        bad = z.testzip()
        cnt = len(z.infolist())
    expect = len(files) + 1
    ok = (bad is None) and (cnt == expect)
    print("  %-18s %3d 文件  %7.1f KB  ->  %s  %s"
          % (name, len(files), os.path.getsize(zip_path) / 1024.0,
             os.path.basename(zip_path), "OK" if ok else "校验失败"))
    if not ok:
        print("     条目 %d != 期望 %d, testzip=%s" % (cnt, expect, bad))
    return zip_path if ok else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="+")
    ap.add_argument("--out", default=DESKTOP)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    print("技能根目录:", SKILLS_ROOT)
    print("输出目录  :", a.out)
    print("")
    bad = 0
    for n in a.names:
        if pack(n, a.out) is None:
            bad += 1
    print("")
    print("完成 %d 个，失败 %d 个" % (len(a.names) - bad, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
