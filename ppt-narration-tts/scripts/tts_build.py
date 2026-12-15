# -*- coding: utf-8 -*-
"""按口播稿.md 逐页合成音频（edge-tts），统一成 48k/16bit/单声道 WAV。

用法:
  python tts_build.py --list-voices
  python tts_build.py --md 口播稿.md --out audio [--voice yunxi|xiaoxiao|yunyang|yunjian]
                      [--rate +5%] [--lead 0.3] [--tail 0.4]
                      [--merge-preview 口播稿-试听.mp3]
"""

import argparse
import io
import json
import os
import subprocess
import sys
import time
import wave

# 可选音色：短名 -> (edge-tts 全名, 说明)。默认男声（云扬）。
VOICES = {
    "yunyang":   ("zh-CN-YunyangNeural",   "云扬 · 男声 · 新闻播报腔，正式（默认）"),
    "xiaoxiao":  ("zh-CN-XiaoxiaoNeural",  "晓晓 · 女声 · 温和、自然"),
    "yunxi":     ("zh-CN-YunxiNeural",     "云希 · 男声 · 年轻、亲和"),
    "yunjian":   ("zh-CN-YunjianNeural",   "云健 · 男声 · 沉稳、讲述感"),
}
DEFAULT_VOICE = "yunyang"


def resolve_voice(name):
    """支持短名（yunxi / xiaoxiao）或 edge-tts 全名。"""
    if not name:
        name = DEFAULT_VOICE
    key = name.strip().lower()
    if key in VOICES:
        return VOICES[key][0]
    if key.startswith("zh-") or key.startswith("en-"):
        return name.strip()
    raise SystemExit("未知音色 %r，可用: %s（也可直接给 edge-tts 全名，如 zh-CN-YunxiNeural）"
                     % (name, ", ".join(VOICES)))


def parse_md(path):
    pages, cur, title = [], None, None
    for line in io.open(path, encoding="utf-8"):
        s = line.rstrip("\n")
        if s.startswith("## "):
            cur = []
            title = s[3:].strip()
            pages.append((title, cur))
        elif cur is not None:
            t = s.strip()
            if not t or t[0] in "#>|" or t.startswith("---"):
                continue
            cur.append(t)
    return [(t, "".join(c)) for t, c in pages if "".join(c).strip()]


def ffprobe_dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    return float(r.stdout.strip())


def peak(path):
    w = wave.open(path)
    n = w.getnframes()
    raw = w.readframes(n)
    w.close()
    if not raw:
        return 0
    import array
    a = array.array("h")
    a.frombytes(raw[: len(raw) // 2 * 2])
    return max(abs(x) for x in a) / 32768.0


def synth(text, voice, rate, mp3, tries=3):
    """edge-tts 偶发 NoAudioReceived，重试几次；仍失败则带上下文退出。"""
    last = ""
    for k in range(1, tries + 1):
        r = subprocess.run([sys.executable, "-m", "edge_tts", "--voice", voice,
                            "--text", text, "--rate=" + rate,
                            "--write-media", mp3], capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(mp3) and os.path.getsize(mp3) > 512:
            return
        last = (r.stderr or r.stdout or "").strip().splitlines()[-1:] or [""]
        last = last[0]
        if k < tries:
            time.sleep(1.5 * k)
    raise SystemExit("edge-tts 合成失败（已重试 %d 次）: %s\n文本: %s"
                     % (tries, last, text[:40]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--voice", default=DEFAULT_VOICE,
                    help="yunxi(男,默认) | xiaoxiao(女) | yunyang | yunjian，或 edge-tts 全名")
    ap.add_argument("--rate", default="+5%")
    ap.add_argument("--lead", type=float, default=0.3)
    ap.add_argument("--tail", type=float, default=0.4)
    ap.add_argument("--merge-preview", default=None)
    ap.add_argument("--no-synth", action="store_true",
                    help="只复用已有 wav，不重新合成")
    ap.add_argument("--list-voices", action="store_true", help="列出可选音色后退出")
    args = ap.parse_args()

    if args.list_voices:
        for k, (v, desc) in VOICES.items():
            print("%-10s %-24s %s%s" % (k, v, desc, "  ← 默认" if k == DEFAULT_VOICE else ""))
        return

    args.voice = resolve_voice(args.voice)
    print("音色:", args.voice, "| 语速:", args.rate)

    os.makedirs(args.out, exist_ok=True)
    pages = parse_md(args.md)
    if not pages:
        sys.exit("口播稿解析为空：确认每页用 '## 标题' 分节")

    rows, total = [], 0.0
    print("%-26s %5s %8s %7s %6s" % ("页", "字数", "时长s", "字/秒", "峰值"))
    for i, (title, text) in enumerate(pages, 1):
        mp3 = os.path.join(args.out, "p%02d.mp3" % i)
        wav = os.path.join(args.out, "p%02d.wav" % i)
        if not (args.no_synth and os.path.exists(wav)):
            synth(text, args.voice, args.rate, mp3)
            r = subprocess.run(
                ["ffmpeg", "-y", "-i", mp3, "-af",
                 "aresample=48000,adelay=%d|%d,apad=pad_dur=%.2f"
                 % (args.lead * 1000, args.lead * 1000, args.tail),
                 "-ac", "1", "-c:a", "pcm_s16le", wav],
                capture_output=True, text=True)
            if r.returncode != 0:
                sys.exit("ffmpeg 失败:\n" + r.stderr[-600:])
        d = ffprobe_dur(wav)
        pk = peak(wav)
        cps = len(text) / max(d - args.lead - args.tail, 0.1)
        flag = ""
        if d < 1:
            flag = "  <-- 太短，检查文本"
        elif pk < 0.02:
            flag = "  <-- 疑似静音"
        elif len(text) >= 60 and not (3.0 <= cps <= 8.0):
            flag = "  <-- 语速异常"
        total += d
        rows.append({"page": i, "title": title, "chars": len(text),
                     "wav": os.path.abspath(wav), "duration": round(d, 2)})
        print("%-26s %5d %8.2f %7.2f %6.2f%s" % (title[:26], len(text), d, cps, pk, flag))

    print("-" * 58)
    print("合计 %.1f s = %d 分 %02d 秒（%d 页 / %d 字）"
          % (total, int(total // 60), int(total % 60), len(rows), sum(r["chars"] for r in rows)))

    manifest = {"voice": args.voice, "rate": args.rate, "lead": args.lead,
                "tail": args.tail, "total": round(total, 2), "pages": rows}
    with io.open(os.path.join(args.out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)

    if args.merge_preview:
        lst = os.path.join(args.out, "_list.txt")
        with io.open(lst, "w", encoding="utf-8") as f:
            for r in rows:
                f.write("file '%s'\n" % r["wav"].replace("\\", "/"))
        r = subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                            "-c:a", "libmp3lame", "-b:a", "64k", args.merge_preview],
                           capture_output=True, text=True)
        os.remove(lst)
        if r.returncode != 0:
            sys.exit("拼接试听失败:\n" + r.stderr[-600:])
        print("整篇试听:", args.merge_preview, "%.1f s" % ffprobe_dur(args.merge_preview))


if __name__ == "__main__":
    main()
