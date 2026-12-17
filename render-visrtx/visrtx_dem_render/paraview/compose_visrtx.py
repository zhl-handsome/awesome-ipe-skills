"""把 VisRTX 的透明底 PNG 合成为白底 + 右侧 matplotlib 色标条（服务器端 conda python 执行）。

用法：python compose_visrtx.py <raw.png> [<out.png>]
读取同名 .json（clim/size），输出最终 PNG。
"""
import io
import json
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import cm, colors
import numpy as np
from PIL import Image

matplotlib.rcParams['font.sans-serif'] = ['Noto Sans CJK SC', 'Noto Serif CJK SC', 'DejaVu Sans']
matplotlib.rcParams['axes.unicode_minus'] = False
CMAP = 'turbo'


def bar_image(clim, height_px):
    fig = plt.figure(figsize=(1.55, height_px / 100.0), dpi=100)
    ax = fig.add_axes([0.10, 0.04, 0.26, 0.92])
    cb = fig.colorbar(cm.ScalarMappable(norm=colors.Normalize(*clim), cmap=CMAP),
                      cax=ax, orientation='vertical')
    cb.set_label('|v| (m/s)', fontsize=13, labelpad=6)
    cb.ax.tick_params(labelsize=11, length=3)
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=100, facecolor='white')
    plt.close(fig)
    buf.seek(0)
    im = Image.open(buf).convert('RGB')
    im.load()
    return im


def main(raw, out=None):
    out = out or raw.replace('.png', '_final.png')
    meta = {}
    jf = raw + '.json'
    if os.path.isfile(jf):
        meta = json.load(open(jf, encoding='utf-8'))
    clim = tuple(meta.get('clim', [0.0, 1.0]))

    im = Image.open(raw)
    rgba = im.convert('RGBA')
    white = Image.new('RGBA', rgba.size, (255, 255, 255, 255))
    flat = Image.alpha_composite(white, rgba).convert('RGB')

    bar = bar_image(clim, flat.height)
    canvas = Image.new('RGB', (flat.width + bar.width, flat.height), 'white')
    canvas.paste(flat, (0, 0))
    canvas.paste(bar, (flat.width, 0))
    canvas.save(out)
    print('合成完成: %s (%.0f KB, %dx%d, clim=0~%.3f)' % (
        os.path.basename(out), os.path.getsize(out) / 1024, canvas.width, canvas.height, clim[1]))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
