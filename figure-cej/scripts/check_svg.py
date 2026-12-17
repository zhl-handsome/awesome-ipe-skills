# -*- coding: utf-8 -*-
"""SVG 结构检查：viewBox、禁用元素、坐标精度、id 重复、尺寸单位。

    python check_svg.py fig.svg [fig2.svg ...]

退出码：0 = 通过（可能有 WARN），1 = 有 FAIL。
"""
import re
import sys
import xml.etree.ElementTree as ET

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

NS = "{http://www.w3.org/2000/svg}"
BANNED = {
    "image": "位图内嵌，非矢量",
    "filter": "滤镜渲染不一致",
    "mask": "部分工具不支持，建议 evenodd 挖洞",
    "foreignObject": "导出 PNG 时渲染异常",
}
PRECISION_RE = re.compile(r"\d+\.(\d{4,})")


def check(path):
    fails, warns = [], []
    try:
        tree = ET.parse(path)
    except ET.ParseError as e:
        return ["XML 解析失败: %s" % e], []
    root = tree.getroot()

    vb = root.get("viewBox")
    if not vb:
        fails.append("缺少 viewBox")
    nums = []
    if vb:
        try:
            nums = [float(x) for x in re.split(r"[ ,]+", vb.strip()) if x]
        except ValueError:
            fails.append("viewBox 不是 4 个数字: %s" % vb)
    if len(nums) == 4:
        for attr, idx in (("width", 2), ("height", 3)):
            v = (root.get(attr) or "").strip()
            m = re.match(r"([\d.]+)", v)
            if m and abs(float(m.group(1)) - nums[idx]) > 0.5:
                warns.append("%s=%s 与 viewBox 的 %g 不一致，缩放会错位" % (attr, v, nums[idx]))

    counts = {}
    ids = {}
    maxdec = 0
    for el in root.iter():
        tag = el.tag.replace(NS, "")
        counts[tag] = counts.get(tag, 0) + 1
        eid = el.get("id")
        if eid:
            ids[eid] = ids.get(eid, 0) + 1
        for k, v in el.attrib.items():
            # 只查布局坐标；path 的 d 与 points 是几何数据，长小数属正常
            if k in ("x", "y", "cx", "cy", "r", "x1", "y1", "x2", "y2", "width", "height"):
                m = PRECISION_RE.search(v or "")
                if m:
                    maxdec = max(maxdec, len(m.group(1)))

    for tag, why in BANNED.items():
        if counts.get(tag):
            fails.append("<%s> x%d —— %s" % (tag, counts[tag], why))
    if counts.get("text"):
        warns.append("<text> x%d —— 依赖字体，若要交付请确认 svg.fonttype 设成 path"
                     % counts["text"])

    dup = [k for k, v in ids.items() if v > 1]
    if dup:
        fails.append("id 重复: %s" % ", ".join(dup[:5]))

    if maxdec >= 5:
        warns.append("布局坐标小数位达 %d 位：手工绘制建议 ≤2；matplotlib 输出可忽略"
                     % maxdec)

    if counts.get("path", 0) > 20000:
        warns.append("path 元素 %d 个，考虑简化或改用位图" % counts["path"])

    return fails, warns


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    bad = 0
    for p in sys.argv[1:]:
        fails, warns = check(p)
        status = "FAIL" if fails else ("WARN" if warns else "OK  ")
        print("%s  %s" % (status, p))
        for f in fails:
            print("      ! " + f)
        for w in warns:
            print("      - " + w)
        if fails:
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
