# -*- coding: utf-8 -*-
"""把逐页音频装进 PPT，设置"进页自动播放 + 播完自动翻页"，另存 .ppsx。

用法:
  python assemble.py --pptx 原稿.pptx --audio audio --ppsx 成品-配音版.ppsx
                     [--pad 0.2] [--update-pptx]
"""

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

import win32com.client as win32

PPSX_FMT = 28          # ppSaveAsOpenXMLShow；39/40 在本版 PowerPoint 上不生效
TRIGGER_AFTER_PREV = 3
ADVANCE_USE_TIMINGS = 2


def dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    return float(r.stdout.strip())


def patch_delays(src, dst):
    """把媒体节点里残留的 delay="indefinite" 改成 0（自动开始）。"""
    zin = zipfile.ZipFile(src)
    zout = zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED)
    n = 0
    for item in zin.infolist():
        data = zin.read(item.filename)
        if re.match(r"ppt/slides/slide\d+\.xml$", item.filename):
            s = data.decode("utf8")
            k = s.count('<p:cond delay="indefinite"/>')
            if k:
                data = s.replace('<p:cond delay="indefinite"/>',
                                 '<p:cond delay="0"/>').encode("utf8")
                n += k
        zout.writestr(item, data)
    zout.close()
    zin.close()
    return n


def audit(path):
    z = zipfile.ZipFile(path)
    pp = z.read("ppt/presProps.xml").decode("utf8")
    show = re.search(r"<p:showPr[^>]*>", pp)
    wavs = [n for n in z.namelist() if n.lower().endswith(".wav")]
    bad = []
    for n in (x for x in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", x)):
        s = z.read(n).decode("utf8")
        if 'nodeType="clickEffect"' in s or '<p:cond delay="indefinite"/>' in s:
            bad.append(n)
    ct = z.read("[Content_Types].xml").decode("utf8")
    is_show = "presentationml.slideshow.main+xml" in ct
    print("审计 %s: 内嵌 wav=%d | showPr=%s | ppsx=%s | 未修复页=%s"
          % (os.path.basename(path), len(wavs), show.group(0) if show else "NONE",
             is_show, bad or "无"))
    return not bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pptx", required=True)
    ap.add_argument("--audio", required=True, help="tts_build.py 的输出目录")
    ap.add_argument("--ppsx", required=True)
    ap.add_argument("--pad", type=float, default=0.2, help="翻页余量（秒）")
    ap.add_argument("--update-pptx", action="store_true")
    args = ap.parse_args()

    man = json.load(io.open(os.path.join(args.audio, "manifest.json"), encoding="utf-8"))
    pages = man["pages"]
    tmp = tempfile.mkdtemp(prefix="narrate_")
    stage = os.path.join(tmp, "stage.pptx")
    patched = os.path.join(tmp, "stage_patched.pptx")
    shutil.copy(args.pptx, stage)

    app = win32.Dispatch("PowerPoint.Application")
    pres = app.Presentations.Open(stage, False, False, False)
    n = pres.Slides.Count
    if n != len(pages):
        pres.Close()
        app.Quit()
        sys.exit("页数不匹配：PPT %d 页，音频 %d 条" % (n, len(pages)))
    pw, ph = pres.PageSetup.SlideWidth, pres.PageSetup.SlideHeight

    for i, pg in enumerate(pages, 1):
        s = pres.Slides.Item(i)
        # 先清掉旧的动画节点，否则重复运行会残留 clickEffect 孤儿节点
        seq0 = s.TimeLine.MainSequence
        for k in range(seq0.Count, 0, -1):
            seq0.Item(k).Delete()
        for k in range(s.Shapes.Count, 0, -1):
            if s.Shapes.Item(k).Type == 16:      # msoMedia
                s.Shapes.Item(k).Delete()
        d = dur(pg["wav"])
        m = s.Shapes.AddMediaObject2(pg["wav"], False, True, pw - 10, ph - 10)
        m.Left, m.Top, m.Width, m.Height = pw - 10, ph - 10, 8, 8
        # 必须先"占位"生成动画节点（PlayOnEntry 单独用不够，但能催生 clickEffect 节点）
        m.AnimationSettings.PlaySettings.PlayOnEntry = True
        tr = s.SlideShowTransition
        tr.AdvanceOnTime = True
        tr.AdvanceTime = round(d + args.pad, 2)
        print("P%-2d %.2fs 停留=%.2fs" % (i, d, tr.AdvanceTime))

    pres.SlideShowSettings.AdvanceMode = ADVANCE_USE_TIMINGS
    pres.Save()
    pres.Close()
    app.Quit()

    # 第二遍：媒体刚插入时动画节点还没生成，必须重新打开再改触发方式
    app = win32.Dispatch("PowerPoint.Application")
    pres = app.Presentations.Open(stage, False, False, False)
    for i in range(1, pres.Slides.Count + 1):
        seq = pres.Slides.Item(i).TimeLine.MainSequence
        for k in range(1, seq.Count + 1):
            seq.Item(k).Timing.TriggerType = TRIGGER_AFTER_PREV
    pres.SlideShowSettings.AdvanceMode = ADVANCE_USE_TIMINGS
    pres.Save()
    pres.Close()
    app.Quit()
    print("触发方式已改为 after previous")

    print("修正 indefinite 数量:", patch_delays(stage, patched))
    if not audit(patched):
        print("警告：仍有未自动化的页，检查 media 动画")

    app = win32.Dispatch("PowerPoint.Application")
    p2 = app.Presentations.Open(patched, False, False, False)
    if os.path.exists(args.ppsx):
        os.remove(args.ppsx)
    p2.SaveAs(args.ppsx, PPSX_FMT)
    p2.Close()
    app.Quit()

    if args.update_pptx:
        shutil.copy(patched, args.pptx)
        print("已覆盖回:", args.pptx)
    ok = audit(args.ppsx)
    shutil.rmtree(tmp, ignore_errors=True)
    print("完成 →", args.ppsx)
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
