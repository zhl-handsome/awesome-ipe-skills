# -*- coding: utf-8 -*-
"""把 demms-report 及其配套技能打成一个包（一个 zip，多技能目录）。

    python bundle_skill_kit.py                # 打默认套装，输出到桌面
    python bundle_skill_kit.py --out <输出目录>   # 指定输出目录
"""
import argparse
import datetime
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

KIT = [
    ("demms-report", "内容层：报告骨架、指标口径、图表编号、格式路由"),
    ("math-typesetting", "公式与符号总则（各技能副本的同步源）"),
    ("docx-cn", "Word 排版：字体、三线表、OMML、交叉引用"),
    ("deck-demms", "DEMMS 模板 PPT（含 56 MB 母版）"),
    ("figure-cej", "科研图：CEJ 风格、色带、SVG 导出、数据诚信"),
    ("chart-echarts", "交互式 Web 图表"),
    ("render-pyvista", "DEM 粒子动画（PyVista）"),
    ("render-visrtx", "光追渲染（VisRTX）"),
    ("cej-graphical-abstract", "图形摘要"),
    ("ppt-master", "改造已有 PPT"),
]

EXCLUDE_DIRS = {"__pycache__", ".git", ".idea", ".vscode", "tmp"}
EXCLUDE_EXT = {".pyc", ".pyo", ".tmp", ".log", ".bak"}


def walk(root):
    out = []
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if d not in EXCLUDE_DIRS)
        for f in sorted(fn):
            if os.path.splitext(f)[1].lower() in EXCLUDE_EXT:
                continue
            full = os.path.join(dp, f)
            if not os.path.islink(full):
                out.append(full)
    return out


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def fm_name(d):
    p = os.path.join(d, "SKILL.md")
    if not os.path.isfile(p):
        return None
    t = io.open(p, encoding="utf-8", errors="replace").read()
    m = re.search(r"^name:\s*(\S+)", t, re.M)
    return m.group(1) if m else None


def missing_refs(d, files):
    t = io.open(os.path.join(d, "SKILL.md"), encoding="utf-8", errors="replace").read()
    rel = {os.path.relpath(f, d).replace(os.sep, "/") for f in files}
    return [m.group(1) for m in re.finditer(r"`((?:references|scripts|assets)/[^`\s]+)`", t)
            if m.group(1) not in rel]


def build_readme(top, stamp, payload):
    rows = "\n".join("| `%s` | %s |" % (n, d) for n, d, _, _ in payload)
    L = []
    L.append("# DEMMS 报告工具套装")
    L.append("")
    L.append("打包日期：%s" % stamp)
    L.append("")
    L.append("## 安装")
    L.append("")
    L.append("把 8 个技能目录解压到 `~/.codex/skills/` 下，重启会话即可。")
    L.append("每个技能都**自包含**：单独拿走任何一个也能用，不依赖同包里的其他技能。")
    L.append("")
    L.append("## 技能清单")
    L.append("")
    L.append("| 技能 | 作用 |")
    L.append("|---|---|")
    L.append(rows)
    L.append("")
    L.append("## 典型流程")
    L.append("")
    L.append("1. `demms-report` 定报告骨架、指标口径、图表编号；")
    L.append("2. `figure-cej` / `render-pyvista` / `chart-echarts` 出图；")
    L.append("3. `math-typesetting` 管公式与符号（各技能内是只读副本）；")
    L.append("4. `docx-cn` / `deck-demms` 落成 Word 或 PPT。")
    L.append("")
    L.append("## 自检命令")
    L.append("")
    L.append("```bash")
    L.append("python math-typesetting/scripts/sync_math_spec.py --check")
    L.append("python figure-cej/scripts/check_svg.py fig.svg")
    L.append("python figure-cej/scripts/compare_colormap.py cbar.png --preset rainbow_uniform")
    L.append("python demms-report/scripts/bundle_skill_kit.py")
    L.append("```")
    L.append("")
    L.append("`MANIFEST.txt` 逐文件列出 sha256 与字节数，可核对完整性。")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=DESKTOP)
    ap.add_argument("--name", default="demms-report-kit")
    a = ap.parse_args()
    stamp = datetime.date.today().strftime("%Y%m%d")
    top = "%s-%s" % (a.name, stamp)
    os.makedirs(a.out, exist_ok=True)
    zip_path = os.path.join(a.out, top + ".zip")

    print("技能根目录:", SKILLS_ROOT)
    print("输出:", zip_path)
    print("")
    payload = []
    bad = 0
    for name, desc in KIT:
        d = os.path.join(SKILLS_ROOT, name)
        if not os.path.isdir(d):
            print("  !! 缺技能:", name)
            bad += 1
            continue
        files = walk(d)
        if fm_name(d) != name:
            print("  !! %s 的 frontmatter name 不匹配" % name)
            bad += 1
            continue
        miss = missing_refs(d, files)
        if miss:
            print("  !! %s 引用缺失: %s" % (name, ", ".join(miss)))
            bad += 1
            continue
        mb = sum(os.path.getsize(f) for f in files) / 1048576.0
        print("  + %-18s %3d 文件 %7.1f MB" % (name, len(files), mb))
        payload.append((name, desc, d, files))
    if bad:
        sys.exit("有 %d 个技能未通过校验，终止" % bad)

    man = ["# MANIFEST  %s" % top, "# packed: %s" % stamp, "# versions:"]
    for _nm, _d, _dd, _f in payload:
        _vp = os.path.join(_dd, "VERSION")
        if os.path.isfile(_vp):
            _v = io.open(_vp, encoding="utf-8").read().strip()
            man.append("#   %-24s %s" % (_nm, _v))
    man.append("")
    total = 0
    for name, desc, d, files in payload:
        for f in files:
            total += os.path.getsize(f)
            man.append("%s  %10d  %s" % (sha(f), os.path.getsize(f),
                                         os.path.join(name, os.path.relpath(f, d)).replace(os.sep, "/")))

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        z.writestr("%s/README.md" % top, build_readme(top, stamp, payload).encode("utf-8"))
        z.writestr("%s/MANIFEST.txt" % top, ("\n".join(man) + "\n").encode("utf-8"))
        n = 0
        for name, desc, d, files in payload:
            for f in files:
                z.write(f, "%s/%s/%s" % (top, name, os.path.relpath(f, d).replace(os.sep, "/")),
                        compress_type=zipfile.ZIP_DEFLATED)
                n += 1

    with zipfile.ZipFile(zip_path) as z:
        bad_zip = z.testzip()
        cnt = len(z.infolist())
    print("")
    print("文件 %d，原始 %.1f MB，zip %.1f MB，条目 %d，testzip=%s"
          % (n, total / 1048576, os.path.getsize(zip_path) / 1048576, cnt, bad_zip))
    return 0 if bad_zip is None else 1


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
