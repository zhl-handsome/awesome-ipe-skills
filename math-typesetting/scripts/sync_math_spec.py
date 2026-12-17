# -*- coding: utf-8 -*-
"""把 references/spec.md 同步成各格式技能里的只读副本。

    python sync_math_spec.py --check   # 只检查是否漂移
    python sync_math_spec.py           # 写入或更新
"""
import hashlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SPEC = os.path.join(SKILL, "references", "spec.md")
VERSION = io.open(os.path.join(SKILL, "VERSION"), encoding="utf-8").read().strip()

TARGETS = [
    "docx-cn",
    "deck-demms",
    "chart-echarts",
    "render-pyvista",
    "render-visrtx",
    "figure-cej",
    "figure-abstract",
    "cej-graphical-abstract",
    "ppt-master",
]

HEADER = (
    "<!-- 本文件由 math-typesetting/scripts/sync_math_spec.py 生成，请勿手改 -->\n"
    "<!-- spec-version: {ver} -->\n\n"
)


def build():
    body = io.open(SPEC, encoding="utf-8").read().rstrip()
    return HEADER.format(ver=VERSION) + body + "\n"


def main():
    check = "--check" in sys.argv
    content = build()
    sha = hashlib.sha256(content.encode("utf-8")).hexdigest()[:12]
    root = os.path.dirname(SKILL)
    drift = 0
    for name in TARGETS:
        skill_dir = os.path.join(root, name)
        if not os.path.isdir(skill_dir):
            print("  跳过（不存在）", name)
            continue
        dst = os.path.join(skill_dir, "references", "math-typesetting.md")
        cur = io.open(dst, encoding="utf-8").read() if os.path.isfile(dst) else ""
        if cur == content:
            print("  OK     ", name)
            continue
        drift += 1
        if check:
            print("  漂移   ", name)
        else:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            io.open(dst, "w", encoding="utf-8", newline="\n").write(content)
            print("  写入   ", name)
    print("")
    print("spec-version {v}  sha {s}  漂移 {d} 个".format(v=VERSION, s=sha, d=drift))
    return 1 if (check and drift) else 0


if __name__ == "__main__":
    sys.exit(main())
