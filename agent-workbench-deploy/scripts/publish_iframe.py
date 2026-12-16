#!/usr/bin/env python3
"""把工作台发布到 wiki 板块（正文只有一段 iframe）。

依赖同仓库的 vpeg-wiki-summary 技能（调用它的 CLI 完成登录与写入）。

用法：
    python publish_iframe.py --section 8 --title MTO-Reactor-Workbench \
        --url http://<node>:8092/ --ver 20261216d \
        [--slug-file .slug.txt] [--vpeg <path/to/vpeg.py>]

行为（幂等）：
    - 板块里已有同名文档 → update（标题 + 正文）
    - 没有 → new；新建后站点可能不回跳文档页，按标题回列表认领
    - 失败（配额、403、登录）原样打印站点返回，不假装成功
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

DEFAULT_VPEG = Path(__file__).resolve().parents[2] / "vpeg-wiki-summary" / "scripts" / "vpeg.py"


def body_for(url: str, ver: str, height: int = 1220) -> str:
    src = f"{url.rstrip('/')}/?v={ver}" if ver else url.rstrip("/") + "/"
    return (
        f'<iframe src="{src}" title="workbench" loading="lazy" referrerpolicy="no-referrer"\n'
        f'        style="width:100%;height:{height}px;border:1px solid #d8dee7;'
        f'border-radius:8px;background:#ffffff;display:block"></iframe>'
    )


def run(vpeg: Path, args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-X", "utf8", str(vpeg), *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--section", type=int, required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--url", required=True, help="工作台地址，如 http://192.168.1.10:8092/")
    ap.add_argument("--ver", default="", help="缓存穿透版本号，如 20261216d")
    ap.add_argument("--height", type=int, default=1220)
    ap.add_argument("--slug-file", default=".slug.txt")
    ap.add_argument("--vpeg", default=str(DEFAULT_VPEG))
    args = ap.parse_args()

    vpeg = Path(args.vpeg)
    if not vpeg.is_file():
        print(f"找不到 vpeg CLI：{vpeg}（可用 --vpeg 指定）", file=sys.stderr)
        return 2

    body = body_for(args.url, args.ver, args.height)
    tmp = Path(".iframe-body.md")
    tmp.write_text(body, encoding="utf-8")

    listing = run(vpeg, ["ls", str(args.section)])
    if listing.returncode != 0:
        print(listing.stdout + listing.stderr, file=sys.stderr)
        return listing.returncode

    existing = [line for line in listing.stdout.splitlines() if args.title in line]
    if existing:
        slug = existing[0].split()[-1]
        res = run(vpeg, ["update", slug, "--body-file", str(tmp)])
        action = f"update {slug}"
    else:
        res = run(vpeg, ["new", "--section", str(args.section), "--title", args.title,
                         "--body-file", str(tmp)])
        action = "new"

    print(res.stdout.strip() or res.stderr.strip())
    if res.returncode != 0:
        return res.returncode

    if "已新建" in res.stdout or "已保存" in res.stdout:
        slug = res.stdout.split("：")[-1].split("（")[0].strip()
        Path(args.slug_file).write_text(slug, encoding="utf-8")
        print(f"{action} ok -> {slug}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
