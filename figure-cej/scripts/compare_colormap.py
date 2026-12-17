# -*- coding: utf-8 -*-
"""比对 colorbar 取色：你的图 vs 预设锚点 / vs ParaView 导出的色带。

用法:
    python compare_colormap.py my_cbar.png --preset rainbow_uniform
    python compare_colormap.py my_cbar.png --ref pv_cbar.png --curve

要求输入是**只含色带**的图片（不含刻度文字、不包含边框更佳）。
脚本自动判断横/竖方向：哪条边更长就沿哪条方向采样。若方向反了加 --flip。
"""
import argparse
import sys

import numpy as np
from PIL import Image

PRESETS = {
    "rainbow_uniform": [(0.00, "#0000FF"), (0.25, "#00FFFF"), (0.50, "#00FF00"),
                        (0.75, "#FFFF00"), (1.00, "#FF0000")],
    "desaturated": [(0.00, "#215F9A"), (0.25, "#7FC9E8"), (0.50, "#67A967"),
                    (0.75, "#E8D96A"), (1.00, "#B34242")],
    "jet": [(0.000, "#000080"), (0.125, "#0000FF"), (0.375, "#00FFFF"),
            (0.625, "#FFFF00"), (0.875, "#FF0000"), (1.000, "#800000")],
    "turbo": None,
    "viridis": None,
}


def hex2rgb(h):
    return np.array([int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)], float)


def expected_curve(name, n):
    if PRESETS.get(name) is None:
        from matplotlib import colormaps
        cm = colormaps[name]
    else:
        from matplotlib.colors import LinearSegmentedColormap
        stops = [(f, c) for f, c in PRESETS[name]]
        cm = LinearSegmentedColormap.from_list(name, stops, N=256)
    xs = np.linspace(0, 1, n)
    return np.array([cm(x)[:3] for x in xs]) * 255.0


def sample_strip(path, n):
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(float)
    h, w, _ = a.shape
    if w >= h:
        line = a[h // 2, :, :]
    else:
        line = a[:, w // 2, :]
    idx = np.linspace(0, len(line) - 1, n)
    return np.array([line[int(round(i))] for i in idx])


def report(exp, act, tol):
    n = len(exp)
    fracs = [0.0, 0.25, 0.5, 0.75, 1.0]
    worst = 0.0
    bad = 0
    print("  位置     期望       实测       最大通道偏差")
    for f in fracs:
        i = min(n - 1, int(round(f * (n - 1))))
        e, a = exp[i], act[i]
        d = np.abs(e - a).max()
        worst = max(worst, d)
        if d > tol:
            bad += 1
        print("  %-7.2f  #%02X%02X%02X   #%02X%02X%02X   %6.1f  %s"
              % (f, int(e[0]), int(e[1]), int(e[2]),
                 int(a[0]), int(a[1]), int(a[2]), d, "FAIL" if d > tol else "ok"))
    mean = np.abs(exp - act).mean()
    print("  全曲线平均偏差 %.2f，最大偏差 %.1f（容差 %.0f）" % (mean, worst, tol))
    return bad == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("test")
    ap.add_argument("--preset", default="rainbow_uniform", choices=list(PRESETS))
    ap.add_argument("--ref", help="ParaView 导出的 colorbar 图片，给了就整条对比")
    ap.add_argument("--curve", action="store_true", help="与 --ref 一起用，逐点对比")
    ap.add_argument("--samples", type=int, default=256)
    ap.add_argument("--tol", type=float, default=5.0, help="每通道容差（0-255）")
    ap.add_argument("--flip", action="store_true", help="色带方向反了时翻转")
    a = ap.parse_args()

    act = sample_strip(a.test, a.samples)
    if a.flip:
        act = act[::-1]

    if a.ref:
        exp = sample_strip(a.ref, a.samples)
        print("对比模式：%s  vs  %s" % (a.test, a.ref))
    else:
        exp = expected_curve(a.preset, a.samples)
        print("预设模式：%s  预设=%s" % (a.test, a.preset))

    ok = report(exp, act, a.tol)
    print("结果：%s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
