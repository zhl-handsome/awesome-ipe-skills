# -*- coding: utf-8 -*-
"""真实放映验证：不做任何输入，轮询当前页码，确认自动播放+自动翻页。

用法:
  python verify_show.py --file 成品.ppsx [--seconds 60] [--min-advances 2]
退出码 0 = 通过；1 = 翻页次数不足（说明计时或媒体没生效）。
"""

import argparse
import sys
import time

import win32com.client as win32


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--min-advances", type=int, default=2)
    args = ap.parse_args()

    app = win32.Dispatch("PowerPoint.Application")
    pres = app.Presentations.Open(args.file, False, False, False)
    st = pres.SlideShowSettings
    st.ShowType = 2                      # ppShowTypeWindow，避免全屏打扰
    t0 = time.time()
    st.Run()
    print("放映启动，全程不做输入，观察 %.0f s" % args.seconds)
    pos, marks = None, []
    try:
        while time.time() - t0 < args.seconds:
            p = app.SlideShowWindows(1).View.CurrentShowPosition
            if p != pos:
                marks.append((round(time.time() - t0, 1), p))
                print("  t=%6.1fs  第 %d 页" % (time.time() - t0, p))
                pos = p
            time.sleep(0.5)
    finally:
        try:
            app.SlideShowWindows(1).View.Exit()
        except Exception:
            pass

    advances = len(marks) - 1
    print("翻页记录:", marks, "→ 自动翻页 %d 次" % advances)
    ok = advances >= args.min_advances
    print("结论:", "通过" if ok else "未通过（检查 useTimings / TriggerType / 媒体是否在画布内）")
    try:
        pres.Close()
    except Exception:
        pass
    app.Quit()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
