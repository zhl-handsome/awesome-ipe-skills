# -*- coding: utf-8 -*-
"""速度矢量模式（ParaView Glyph 风格）：每颗粒一个箭头，方向 = velocity，
长度 ∝ |v|，颜色 = |v|。相机 / 壁面 / 取景与 color 模式完全同一代码路径。

输出 <name>_vector.mp4 / .gif / <name>_vector_f{first,mid,last}.png
"""

import os
import shutil

import numpy as np
import pyvista as pv

from . import io, utils
from .camera import CameraPlan, apply_state


def render_vector(cfg, meta, walls, ffmpeg):
    frames = meta.frames
    n = len(frames)
    vname = meta.velocity_name
    base = f"{cfg.output.name}_vector"

    # 固定 clim：全程 |v| 的 1~99 分位（单一值，色带不逐帧跳变）
    speeds = []
    for _, path in frames:
        v = np.asarray(io.load_mesh(path, cfg.particles.stride).point_data[vname])
        speeds.append(np.linalg.norm(v, axis=1))
    cat = np.concatenate(speeds)
    clim = (float(np.percentile(cat, 1.0)), float(np.percentile(cat, 99.0)))
    print(f"[vector] {n} frames | clim={tuple(round(c, 4) for c in clim)}")

    bg = "white" if cfg.render.background == "transparent" else cfg.render.background
    transparent = cfg.render.background == "transparent"
    pl = pv.Plotter(off_screen=cfg.output.off_screen, window_size=cfg.render.resolution)
    pl.set_background(bg)
    if cfg.render.show_axes:
        pl.add_axes()
    cam = CameraPlan(cfg.camera, meta.bounds)

    show_t = cfg.render.show_time or cfg.render.dt is not None
    ttext = pl.add_text(utils.time_text(cfg, frames[0][0]) if show_t else "",
                        position="upper_left", font_size=12, color="black")

    fdir = os.path.join(cfg.output.dir, "_frames_vector")
    shutil.rmtree(fdir, ignore_errors=True)
    os.makedirs(fdir, exist_ok=True)
    pad = max(4, len(str(n)))
    stills = {0, n // 2, n - 1}
    arrow = pv.Arrow(tip_length=cfg.vector.tip_length, tip_radius=cfg.vector.tip_radius,
                     shaft_radius=cfg.vector.shaft_radius)
    title = f"Speed ({cfg.scalar.unit})" if cfg.scalar.unit else "Speed"
    dyn = []

    for i, (ts, path) in enumerate(frames):
        m = io.load_mesh(path, cfg.particles.stride)
        vel = np.asarray(m.point_data[vname])
        pd = pv.PolyData(np.asarray(m.points))
        pd["vectors"] = vel
        pd["speed"] = np.linalg.norm(vel, axis=1)
        g = pd.glyph(orient="vectors", scale="speed", factor=cfg.vector.factor,
                     geom=arrow)

        for a in dyn:
            pl.remove_actor(a)
        dyn = [pl.add_mesh(mesh, color=wc.color, opacity=wc.opacity, lighting=False)
               for mesh, wc in walls.resolve(ts)]
        pl.add_mesh(g, scalars="speed", cmap=cfg.scalar.cmap, clim=clim,
                    name="quiver", show_scalar_bar=False)
        if i == 0 and cfg.render.show_scalar_bar:
            pl.add_scalar_bar(title=title, n_labels=5, color="black", vertical=True,
                              position_x=0.86, position_y=0.12, width=0.06, height=0.5)
        if show_t:
            ttext.set_text("upper_left", utils.time_text(cfg, ts))
        apply_state(pl, cam.state(0))   # 加完所有 actor 再定相机，与 color 模式一致
        pl.screenshot(os.path.join(fdir, f"frame_{i:0{pad}d}.png"),
                      transparent_background=transparent)
        if i in stills:
            shutil.copy(os.path.join(fdir, f"frame_{i:0{pad}d}.png"),
                        os.path.join(cfg.output.dir, f"{base}_f{i:03d}.png"))
    pl.close()

    produced = []
    pattern = f"frame_%0{pad}d.png"
    if cfg.output.mp4:
        out = os.path.join(cfg.output.dir, f"{base}.mp4")
        utils.encode_mp4(ffmpeg, fdir, out, cfg.render.fps, pattern)
        produced.append(out)
    if cfg.output.gif:
        out = os.path.join(cfg.output.dir, f"{base}.gif")
        utils.encode_gif(ffmpeg, fdir, out, cfg.render.fps, cfg.output.gif_fps,
                         cfg.output.gif_width, cfg.output.gif_frame_stride, pattern)
        produced.append(out)
    produced += [os.path.join(cfg.output.dir, f"{base}_f{i:03d}.png") for i in sorted(stills)]
    if not cfg.output.keep_frames:
        shutil.rmtree(fdir, ignore_errors=True)
    return produced
