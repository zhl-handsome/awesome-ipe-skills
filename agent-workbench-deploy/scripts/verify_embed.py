#!/usr/bin/env python3
"""验收 wiki 页面里的 iframe 工作台：带登录 cookie 开无头浏览器，断言应用真的初始化了。

用法：
    python verify_embed.py --url https://<wiki>/wiki/<slug> \
        [--ready-js "window.__ready === true"] [--selector "#kpis .kpi"] [--shot out.png]

依赖：playwright（chromium/chrome），以及 vpeg-wiki-summary 的登录客户端（--client-dir 指定）。
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def load_client(client_dir: Path):
    sys.path.insert(0, str(client_dir))
    import vpeg_client  # noqa: PLC0415

    return vpeg_client


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--ready-js", default="window.__ready === true")
    ap.add_argument("--selector", default="#kpis .kpi")
    ap.add_argument("--shot", default="")
    ap.add_argument("--client-dir", default=str(Path(__file__).resolve().parents[2] / "vpeg-wiki-summary" / "scripts"))
    args = ap.parse_args()

    os.environ.setdefault("no_proxy", "127.0.0.1,localhost")
    vpeg = load_client(Path(args.client_dir))
    client = vpeg.Vpeg()
    client.login()
    host = args.url.split("//", 1)[-1].split("/", 1)[0]
    cookies = [{"name": c.name, "value": c.value or "", "domain": host,
                "path": c.path or "/", "secure": bool(c.secure)} for c in client.jar]

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True,
                                    args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        ctx = browser.new_context(viewport={"width": 1500, "height": 1000},
                                  device_scale_factor=2)
        ctx.add_cookies(cookies)
        page = ctx.new_page()
        page.set_default_timeout(120_000)
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto(args.url, wait_until="load", timeout=120_000)
        page.wait_for_timeout(1200)

        iframe = page.locator("iframe")
        if iframe.count() == 0:
            print("页面里没有 iframe", file=sys.stderr)
            return 1
        src = (iframe.first.get_attribute("src") or "").split("?")[0]
        print("iframe src:", src)

        frame = next((f for f in page.frames if src and (f.url or "").startswith(src)), None)
        if frame is None:
            print("iframe 没指向目标服务：", [f.url[:60] for f in page.frames], file=sys.stderr)
            return 1

        frame.wait_for_function(args.ready_js, timeout=120_000)
        frame.wait_for_selector(args.selector, timeout=60_000)
        text = frame.locator(args.selector).first.inner_text()
        print("app ready, sample text:", text[:80].replace("\n", " "))

        if args.shot:
            page.screenshot(path=args.shot, full_page=False)
            print("screenshot ->", args.shot)

        if errors:
            print("browser errors:", errors[:3], file=sys.stderr)
            return 1
        browser.close()
    print("VERIFY_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
