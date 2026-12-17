# -*- coding: utf-8 -*-
"""把 Markdown 主源渲染成 docx / html / pdf。

    python build_report.py report.md --to docx
    python build_report.py report.md --to html --katex
    python build_report.py report.md --to pdf  --cjk-font "Microsoft YaHei"

依赖：pandoc（已装）、xelatex（仅 pdf 需要）。
"""
import argparse
import os
import shutil
import subprocess
import sys

PANDOC_CANDIDATES = [
    r"D:\Users\zhl\AppData\Local\Programs\pandoc\pandoc-3.14\pandoc.exe",
    "pandoc",
]


def _default_cjk_font():
    if os.name == "nt":
        return "Microsoft YaHei"
    try:
        from matplotlib import font_manager
        have = {f.name for f in font_manager.fontManager.ttflist}
        for n in ("Noto Sans CJK SC", "Source Han Sans SC",
                  "WenQuanYi Micro Hei", "SimSun", "SimHei"):
            if n in have:
                return n
    except Exception:
        pass
    return "Noto Sans CJK SC"


def find_pandoc():
    for c in PANDOC_CANDIDATES:
        if c == "pandoc":
            p = shutil.which("pandoc")
            if p:
                return p
        elif os.path.isfile(c):
            return c
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--to", required=True, choices=["docx", "html", "pdf"])
    ap.add_argument("--out")
    ap.add_argument("--ref-docx", help="参考 docx 模板（继承字体与样式）")
    ap.add_argument("--cjk-font", default=_default_cjk_font())
    ap.add_argument("--katex", action="store_true", help="html 用 KaTeX 渲染公式")
    args = ap.parse_args()

    pandoc = find_pandoc()
    if not pandoc:
        sys.exit("找不到 pandoc，请先安装或在脚本里改路径")

    src = os.path.abspath(args.src)
    out = args.out or os.path.splitext(src)[0] + "." + args.to
    cmd = [pandoc, src, "-o", out, "--from", "markdown+tex_math_dollars+pipe_tables"]

    if args.to == "docx":
        if args.ref_docx:
            cmd += ["--reference-doc", args.ref_docx]
    elif args.to == "html":
        cmd += ["--standalone", "--embed-resources"]
        if args.katex:
            cmd += ["--katex"]
        else:
            cmd += ["--mathjax"]
    else:
        cmd += ["--pdf-engine=xelatex",
                "-V", "CJKmainfont=" + args.cjk_font,
                "-V", "geometry:margin=2.5cm"]

    print(" ".join(cmd))
    rc = subprocess.call(cmd)
    if rc != 0:
        sys.exit(rc)
    print("输出:", out, "%.1f KB" % (os.path.getsize(out) / 1024))


if __name__ == "__main__":
    main()
