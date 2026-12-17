"""Small helpers: color limits, ffmpeg encoding, logging, version info."""

import datetime
import os
import shutil
import re
import subprocess
import sys

import numpy as np
import pyvista as pv


def find_ffmpeg():
    return shutil.which("ffmpeg")


def time_text(cfg, ts):
    """左上角时间标签：dt 已知 -> 物理时间；否则帧号（与 renderer 一致）。"""
    if cfg.render.dt is not None:
        return f"t = {ts * cfg.render.dt * cfg.render.time_scale:.4g} s"
    return f"Frame {ts}"


def require_ffmpeg():
    exe = find_ffmpeg()
    if not exe:
        raise RuntimeError(
            "ffmpeg not found on PATH. Install it and retry.\n"
            "  - Windows: conda install -c conda-forge ffmpeg  (or download from ffmpeg.org)\n"
            "  - Linux:   sudo apt install ffmpeg   /   conda install -c conda-forge ffmpeg"
        )
    return exe


def compute_clim(values_list, clim):
    """Return (lo, hi) for the global color range from per-frame scalar arrays."""
    if clim.mode == "manual":
        if clim.min is None or clim.max is None:
            raise ValueError("clim.mode=manual requires clim.min and clim.max")
        return float(clim.min), float(clim.max)
    if clim.mode == "percentile":
        # ponytail: concatenates every frame's scalar into one array; for 1e7+ points
        # this is the memory ceiling -> replace with an exact histogram if it ever bites.
        allv = np.concatenate([np.asarray(v).ravel() for v in values_list])
        return float(np.percentile(allv, clim.low)), float(np.percentile(allv, clim.high))
    # global exact
    lo = min(float(np.min(v)) for v in values_list)
    hi = max(float(np.max(v)) for v in values_list)
    if lo == hi:  # degenerate (all equal) -> avoid a zero-width LUT
        hi = lo + 1.0 if lo == 0.0 else lo + abs(lo) * 1e-2
    return lo, hi


def _run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg failed:\n" + "\n".join(proc.stderr.splitlines()[-10:]))


def encode_mp4(ffmpeg, frames_dir, out, fps, pattern):
    _run([ffmpeg, "-y", "-framerate", str(fps), "-i", os.path.join(frames_dir, pattern),
          "-c:v", "libx264", "-preset", "medium", "-crf", "18",
          "-pix_fmt", "yuv420p", "-movflags", "+faststart", out])


def encode_gif(ffmpeg, frames_dir, out, src_fps, gif_fps, width, stride=None, pattern="frame_%05d.png"):
    """Palette-optimised GIF whose FIRST frame is the animation's LAST frame.

    PowerPoint (and most previewers) show a GIF's first frame while it is not
    playing, so the static cover must be the final state.  The last frame is
    hard-linked in front of the regular sequence; the loop then holds on the
    final image for one frame before restarting.
    """
    import glob

    glob_pat = re.sub(r"%0?\d*d", "*", pattern)
    files = sorted(glob.glob(os.path.join(frames_dir, glob_pat)))
    if not files:
        raise FileNotFoundError(f"no frames match {os.path.join(frames_dir, glob_pat)}")
    if stride and stride > 1:
        files = files[::int(stride)]

    seq_dir = os.path.join(frames_dir, "_gifseq")
    if os.path.isdir(seq_dir):
        shutil.rmtree(seq_dir)
    os.makedirs(seq_dir)
    try:
        for i, f in enumerate([files[-1]] + files):
            dst = os.path.join(seq_dir, f"seq_{i:05d}.png")
            try:
                os.link(f, dst)          # same volume: near-zero cost
            except OSError:
                shutil.copy2(f, dst)
        vf = f"fps={gif_fps}"
        vf += f",scale={int(width)}:-2:flags=lanczos"
        vf += ",split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse"
        _run([ffmpeg, "-y", "-framerate", str(src_fps),
              "-i", os.path.join(seq_dir, "seq_%05d.png"),
              "-vf", vf, "-loop", "0", out])
    finally:
        shutil.rmtree(seq_dir, ignore_errors=True)


def version_info():
    import vtk
    return {
        "python": sys.version.split()[0],
        "pyvista": pv.__version__,
        "vtk": vtk.VTK_VERSION,
        "numpy": np.__version__,
        "ffmpeg": find_ffmpeg() or "NOT FOUND",
    }


def now_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def write_log(path, entries):
    with open(path, "w", encoding="utf-8") as fh:
        for k, v in entries.items():
            fh.write(f"{k}: {v}\n")
