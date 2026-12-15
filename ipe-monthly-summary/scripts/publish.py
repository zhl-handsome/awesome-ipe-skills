"""登录 ginn，压缩上传配图，新建或更新当月记录，提交后回读核验。

用法：
    python publish.py build/2026-03/payload.json            # 正式提交
    python publish.py build/2026-03/payload.json --dry-run  # 只看会提交什么
    python publish.py source.md                             # 先构建再提交

凭据：环境变量或工作区 .ginn.env 里的 GINN_USER / GINN_PASSWORD（GINN_BASE 可选）。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build as builder  # noqa: E402
from ginn_client import Ginn, GinnError  # noqa: E402

MAX_WIDTH = 1100


def compress(path: str, max_width: int = MAX_WIDTH) -> str:
    """压到网页宽度，减少打开月报时的等待；无 Pillow 时原样上传。"""
    try:
        from PIL import Image
    except ImportError:
        print("WARN  没有 Pillow，图片按原样上传（可能很大）")
        return path
    image = Image.open(path)
    width, height = image.size
    if width <= max_width:
        return path
    height = int(round(height * max_width / width))
    image = image.resize((max_width, height), Image.LANCZOS)
    if image.mode not in ("RGB", "RGBA", "L", "P"):
        image = image.convert("RGB")
    out = os.path.join(tempfile.mkdtemp(prefix="ginn-img-"), os.path.basename(path))
    if out.lower().endswith((".jpg", ".jpeg")):
        image.save(out, "JPEG", quality=88, optimize=True)
    else:
        image.save(out, "PNG", optimize=True)
    print(f"  {os.path.basename(path)}: {width}px/{os.path.getsize(path)//1024} KB"
          f" -> {max_width}px/{os.path.getsize(out)//1024} KB")
    return out


def load_payload(arg: str):
    if arg.lower().endswith(".json"):
        with open(arg, encoding="utf-8") as fh:
            return json.load(fh)
    payload = builder.build(arg, quiet=True)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("payload", help="payload.json 或源稿 .md")
    parser.add_argument("--dry-run", action="store_true", help="不联网，只报告将提交的内容")
    parser.add_argument("--check", action="store_true", help="只登录并读一遍当月记录，不提交")
    parser.add_argument("--force", action="store_true", help="draft=true 也提交")
    parser.add_argument("--max-width", type=int, default=MAX_WIDTH)
    args = parser.parse_args()

    payload = load_payload(args.payload)
    period = payload["period"]
    html = payload["summary_html"]
    plan = payload["plan_html"]
    images = payload["images"]

    print(f"period {period}  key_work {payload['key_work']!r}")
    print(f"正文 {len(html)} 字符，下月计划 {len(plan)} 字符，图 {len(images)} 张")

    if args.dry_run:
        print("\n--dry-run：未登录、未上传。")
        print("图：", ", ".join(i["src"] for i in images) or "无")
        print("下月计划：")
        for line in plan.splitlines():
            print("  ", line)
        return 0

    if payload.get("draft") and not args.force:
        print("\ndraft=true：技能不会替你提交。确认无误后把源稿的 draft 改成 false，"
              "或加 --force。")
        return 2

    if args.check:
        client = Ginn()
        try:
            client.login()
            serial = client.find_serial(period)
            print(f"登录成功；{period} 的 serial = {serial}"
                  f"（{'尚未提交' if serial == '-1' else '已有记录' if serial else '列表里没有这一行'}）")
            if serial and serial != "-1":
                detail = client.detail(serial)
                print(f"详情页 {len(detail)} 字符，图 {detail.count('<img')} 张")
        except GinnError as exc:
            print(f"ERROR {exc}")
            return 1
        return 0

    client = Ginn()
    try:
        client.login()
        print("登录成功")

        serial = client.find_serial(period)
        if serial is None:
            raise GinnError(f"列表里没有 {period} 这一行，确认 period 是否正确")
        mode = "更新" if serial not in ("-1", None) else "新建"
        print(f"记录 serial={serial}（{mode}）")

        url_map = {}
        for image in images:
            src = image["src"]
            if src in url_map:
                continue
            local = compress(image["path"], args.max_width)
            url = client.upload_image(local)
            url_map[src] = url
            print(f"  上传 {os.path.basename(src)} -> {url}")

        for src, url in url_map.items():
            html = html.replace(f'src="{src}"', f'src="{url}"')
        left = sum(html.count(f'src="{src}"') for src in url_map)
        if left:
            raise GinnError(f"还有 {left} 个图片地址没替换成功")

        client.save(serial, payload["key_work"], payload["year_month"], html, plan)
        print("提交成功（返回跳转页）")

        serial = client.find_serial(period) or serial
        detail = client.detail(serial)
        got_imgs = detail.count("<img")
        problems = []
        if got_imgs != len(url_map):
            problems.append(f"详情页图数 {got_imgs}，预期 {len(url_map)}")
        if payload["key_work"] not in detail:
            problems.append("详情页找不到 key_work")
        for url in url_map.values():
            if url not in detail:
                problems.append(f"详情页缺少图片 {url}")
        if problems:
            print("核验失败：" + "；".join(problems))
            return 1
        print(f"核验通过：图 {got_imgs} 张，字段与正文都在")
        print(f"记录页：{client.base}yueduzongjie_detail.php?serial={serial}")
    except GinnError as exc:
        print(f"ERROR {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
