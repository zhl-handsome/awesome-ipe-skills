"""校验月报源稿：字段、图、字符集、AI 腔、下月计划的口径。

用法：
    python validate.py <源稿.md>

退出码 0 = 通过（可能有警告），1 = 有错误必须改。
"""

from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build as builder  # noqa: E402

FORBIDDEN_PHRASES = [
    "本月概览", "数字速览", "核心物理判断", "综上所述", "总而言之",
    "值得一提的是", "综上所述", "众所周知", "赋能", "闭环打通",
]
SUGGESTION_RE = re.compile(r"建议|意见|希望组里|建议组里|提议|请示")
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
RAW_HTML_RE = re.compile(r"</?[a-zA-Z][^>]*>")
SMART_MINUS_RE = re.compile("[\u207b\u00b2\u00b3]")
PLAN_TITLES = ("下月计划", "下月工作计划", "下月工作计划及意见建议")


def check(path: str) -> int:
    errors, warnings = [], []

    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    meta, body = builder.split_front_matter(text)

    period = meta.get("period", "")
    if not re.fullmatch(r"\d{4}-\d{2}", period):
        errors.append(f"period 缺失或格式不对：{period!r}，应形如 2026-03")

    key_work = meta.get("key_work", "")
    if not (5 <= len(key_work) <= 40):
        errors.append(f"key_work 长度 {len(key_work)}，系统要求 5–40 字：{key_work!r}")

    if not meta.get("window"):
        warnings.append("没有 window（统计区间），正文里最好写一句「本时段（…）」")

    if meta.get("draft", "true").lower() not in ("true", "1", "yes", "on", "false", "0", "no", "off"):
        errors.append(f"draft 只能是 true/false：{meta.get('draft')!r}")

    base = os.path.dirname(os.path.abspath(path))
    for src in re.findall(r"^!\[.*?\]\((\S+)\)\s*$", body, re.M):
        if not os.path.exists(os.path.join(base, src)):
            errors.append(f"图片不存在：{src}")

    if RAW_HTML_RE.search(body):
        errors.append("正文里有 HTML 标签，排版交给构建器，源稿只写 Markdown")

    if "**" in body:
        warnings.append("正文里有 **加粗**，构建时会降级成纯文本，删掉更省事")

    if "——" in body:
        warnings.append("正文里有破折号 ——，月报里一般不需要")

    found = [p for p in FORBIDDEN_PHRASES if p in body]
    if found:
        errors.append("这些词是 AI 腔或凑字数的汇总块，删掉：" + "、".join(found))

    if EMOJI_RE.search(body):
        errors.append("正文里有 emoji")

    odd = sorted(set(SMART_MINUS_RE.findall(body)))
    if odd:
        errors.append("这些字符不在 GBK 内，用 ^2 / ^3 / -4 这种写法：" + " ".join(odd))

    preamble, sections = builder.split_sections(body)
    titles = [s["title"] for s in sections]
    real_sections = [t for t in titles if t not in PLAN_TITLES]
    if not real_sections:
        errors.append("没有 ## 分节，正文至少一个工作小节")
    if len(real_sections) > 8:
        warnings.append(f"工作小节 {len(real_sections)} 个，月报一般 2–5 个")

    plan = next((s for s in sections if s["title"] in PLAN_TITLES), None)
    if plan is None:
        warnings.append("没有「## 下月计划」小节，next_month_plan 会留空")
    else:
        lines = [ln.strip() for ln in plan["lines"] if ln.strip()]
        if not lines:
            errors.append("「下月计划」是空的")
        if not any(re.match(r"^\d+[.、]", ln) for ln in lines):
            warnings.append("下月计划的每条建议用 1. 2. 3. 编号")
        hits = [ln for ln in lines if SUGGESTION_RE.search(ln)]
        if hits:
            errors.append(
                "「下月计划」只写自己的工作计划，不要写意见建议或替组里提要求："
                + " / ".join(h[:24] for h in hits))

    bad = builder.check_gbk(body, key_work, meta.get("window", ""))
    if bad:
        errors.append("这些字符不在 GBK 内，提交后会是乱码：" + " ".join(bad))

    if period and period not in os.path.basename(path):
        warnings.append(f"文件名里没有 {period}，以后不好找")

    for line in [f"WARN  {w}" for w in warnings] + [f"ERROR {e}" for e in errors]:
        print(line)
    if errors:
        print(f"\n{len(errors)} 个错误，{len(warnings)} 个提醒")
        return 1
    print(f"PASS（{len(warnings)} 个提醒）")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sys.exit(check(sys.argv[1]))
