"""把 Markdown 月报源稿转成 ginn 编辑器用的 HTML。不联网。

用法：
    python build.py <源稿.md> [--outdir build] [--quiet]

输出（默认 build/<period>/）：
    summary.html   月度工作总结
    plan.html      下月工作计划
    payload.json   发布器输入（含图片清单与本地绝对路径）

约定：
- 源稿里不写图号、表号，构建时按出现顺序编号：图 1..N、表 1..N；
- `^3`、`^2`、`^-4` 转 <sup>，因为 ⁻ ³ ² 不在 GBK 里；
- 加粗、行内代码、Markdown 链接都降级成纯文本，月报里不留强调排版。
"""

from __future__ import annotations

import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

IMAGE_RE = re.compile(r"^!\[(.*?)\]\((\S+)\)\s*$")
TABLE_SEP_RE = re.compile(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?$")
CN_DIGITS = "一二三四五六七八九十"


def cn_num(n: int) -> str:
    if 1 <= n <= 10:
        return CN_DIGITS[n - 1]
    if n < 20:
        return "十" + CN_DIGITS[n - 11]
    return str(n)


def split_front_matter(text: str):
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    head = text[3:end].strip("\n")
    body = text[end + 4:]
    meta = {}
    for line in head.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if " #" in value and not value.startswith(("'", '"')):
            value = value.split(" #", 1)[0].strip()
        meta[key.strip()] = value.strip("'\"")
    return meta, body.lstrip("\n")


def inline(text: str) -> str:
    out = html_escape(text)
    out = re.sub(r"\^([0-9A-Za-z+\-]+)", r"<sup>\1</sup>", out)
    out = re.sub(r"\*\*(.+?)\*\*", r"\1", out)
    out = re.sub(r"`([^`]+)`", r"\1", out)
    out = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1（\2）", out)
    return out


def html_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def join_lines(lines) -> str:
    out = ""
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if out and out[-1].isascii() and out[-1].isalnum() and line[0].isascii() and line[0].isalnum():
            out += " "
        out += line
    return out


def is_table_start(lines, index: int) -> bool:
    if index + 1 >= len(lines):
        return False
    head, sep = lines[index].strip(), lines[index + 1].strip()
    return head.startswith("|") and bool(TABLE_SEP_RE.match(sep))


def take_table(lines, index: int):
    rows = []
    i = index
    while i < len(lines) and lines[i].strip().startswith("|"):
        rows.append(lines[i].strip())
        i += 1
    return rows, i


def render_table(rows, number: int, caption: str) -> str:
    parts = [f'<p style="text-align:center;">表 {number}' + (f"　{caption}" if caption else "") + "</p>"]
    parts.append('<table border="1" cellspacing="0" cellpadding="5" '
                 'style="border-collapse:collapse;">')
    body_rows = [r for idx, r in enumerate(rows) if idx != 1]  # 跳过分隔行
    for idx, row in enumerate(body_rows):
        cells = [c.strip() for c in row.strip("|").split("|")]
        bg = ' style="background-color:#eeeeee;"' if idx == 0 else ""
        parts.append(f"<tr{bg}>" + "".join(f"<td>{inline(c)}</td>" for c in cells) + "</tr>")
    parts.append("</table>")
    return "\n".join(parts)


def render_blocks(lines, state, base_dir: str):
    out = []
    buffer = []
    pending_caption = None

    def flush():
        nonlocal buffer, pending_caption
        if not buffer:
            return
        text = join_lines(buffer)
        buffer = []
        if text.startswith(("表：", "表:")):
            pending_caption = text[2:].strip()
            return
        out.append(f"<p>{inline(text)}</p>")

    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            flush()
            i += 1
            continue
        if re.match(r"^#\s", line):
            # 一级标题由系统自己渲染（[ 姓名 ] 月度总结（2026-12）），正文里不要
            flush()
            i += 1
            continue
        image = IMAGE_RE.match(line.strip())
        if image:
            flush()
            alt = image.group(1).strip()
            src = image.group(2).strip()
            state["fig"] += 1
            state["images"].append({
                "src": src,
                "path": os.path.normpath(os.path.join(base_dir, src)),
                "caption": alt,
                "number": state["fig"],
            })
            out.append(f'<p style="text-align:center;"><img src="{src}" width="600" /></p>')
            caption = f"图 {state['fig']}" + (f"　{alt}" if alt else "")
            out.append(f'<p style="text-align:center;">{inline(caption)}</p>')
            i += 1
            continue
        if is_table_start(lines, i):
            flush()
            rows, i = take_table(lines, i)
            state["tab"] += 1
            out.append(render_table(rows, state["tab"], pending_caption or ""))
            pending_caption = None
            continue
        buffer.append(line)
        i += 1
    flush()
    return "\n".join(out)


def split_sections(body: str):
    preamble, sections = [], []
    current = None
    for line in body.splitlines():
        if line.startswith("## "):
            current = {"title": line[3:].strip(), "lines": []}
            sections.append(current)
            continue
        if current is None:
            preamble.append(line)
        else:
            current["lines"].append(line)
    return preamble, sections


def check_gbk(*texts):
    bad = set()
    for text in texts:
        for ch in text:
            try:
                ch.encode("gbk")
            except UnicodeEncodeError:
                bad.add(ch)
    return sorted(bad)


def build(source: str, outdir: str = "build", quiet: bool = False):
    with open(source, encoding="utf-8") as fh:
        text = fh.read()
    meta, body = split_front_matter(text)
    base_dir = os.path.dirname(os.path.abspath(source))

    period = meta.get("period", "")
    key_work = meta.get("key_work", "")
    if not period:
        raise SystemExit("源稿缺少 period（形如 2026-03）")
    if not key_work:
        raise SystemExit("源稿缺少 key_work（研究方向/分工，5-40 字）")

    preamble, sections = split_sections(body)
    state = {"fig": 0, "tab": 0, "images": []}
    html_parts = []
    plan_html = ""

    if [ln for ln in preamble if ln.strip()]:
        html_parts.append(render_blocks(preamble, state, base_dir))

    n = 0
    for section in sections:
        title = section["title"]
        if title in ("下月计划", "下月工作计划", "下月工作计划及意见建议"):
            lines = [ln for ln in section["lines"] if ln.strip()]
            plan_html = "\n".join(f"<p>{inline(ln.strip())}</p>" for ln in lines)
            continue
        n += 1
        html_parts.append(f"<h3>{cn_num(n)}、{inline(title)}</h3>")
        html_parts.append(render_blocks(section["lines"], state, base_dir))

    summary_html = "\n".join(p for p in html_parts if p.strip())

    bad = check_gbk(summary_html, plan_html, key_work, meta.get("window", ""))
    target = os.path.join(outdir, period)
    os.makedirs(target, exist_ok=True)
    with open(os.path.join(target, "summary.html"), "w", encoding="utf-8") as fh:
        fh.write(summary_html)
    with open(os.path.join(target, "plan.html"), "w", encoding="utf-8") as fh:
        fh.write(plan_html)

    payload = {
        "period": period,
        "year_month": period,
        "key_work": key_work,
        "window": meta.get("window", ""),
        "name": meta.get("name", ""),
        "draft": meta.get("draft", "true").lower() in ("true", "1", "yes", "on"),
        "summary_html": summary_html,
        "plan_html": plan_html,
        "images": state["images"],
        "source": os.path.abspath(source),
    }
    with open(os.path.join(target, "payload.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)

    if not quiet:
        print(f"period:   {period}")
        print(f"sections: {n}  ({'、'.join(cn_num(i + 1) for i in range(n))})")
        print(f"figures:  {state['fig']}   tables: {state['tab']}")
        print(f"chars:    {len(summary_html)} (html)")
        print(f"gbk:      {'OK' if not bad else 'NOT ENCODABLE: ' + ' '.join(bad)}")
        print(f"out:      {os.path.join(target, 'payload.json')}")
        if payload["draft"]:
            print("note:     draft=true，publish 会拒绝提交；确认后改成 false")
    return payload


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        raise SystemExit(__doc__)
    outdir = "build"
    for i, arg in enumerate(sys.argv):
        if arg == "--outdir" and i + 1 < len(sys.argv):
            outdir = sys.argv[i + 1]
    build(args[0], outdir, quiet="--quiet" in sys.argv)
