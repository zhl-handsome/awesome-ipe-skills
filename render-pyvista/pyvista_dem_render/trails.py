# -*- coding: utf-8 -*-
"""颗粒轨迹模式（Temporal Pathlines 的 PyVista 实现，方法源自知识库
paraview-particle-pathlines）：同一物理颗粒靠 `id` 跨帧连接（同帧唯一 +
跨帧同值），--every 等价 Mask Points，window 等价 Max Track Length，
轨迹线沿程按 |v| 着色。某帧缺该 id 时该点前向填充（不横穿计算域）。

输出 <name>_trails.mp4 / .gif          滑窗轨迹动画 + 当前颗粒灰点
      <name>_trails_static.png         全时段轨迹总览
"""

import os
import shutil

import numpy as np
import pyvista as pv

from . import io, utils
from .camera import CameraPlan, apply_state

ID_CANDIDATES = ["id", "particle_id", "p_id", "pid"]


def _radius_values(mesh, radius_source):
    kind, val = radius_source
    if kind == "array":
        return np.asarray(mesh.point_data[val], float)
    if kind == "diameter":
        return np.asarray(mesh.point_data[val], float) / 2.0
    return np.full(mesh.n_points, float(val))


def _load_tracks(cfg, meta, id_name):
    """全部帧的 id / 位置 / |v| + 每帧 id->row 查找表。"""
    ids, pts, spds, luts = [], [], [], []
    for _, path in meta.frames:
        m = io.load_mesh(path, cfg.particles.stride)
        v = np.asarray(m.point_data[meta.velocity_name])
        i = np.asarray(m.point_data[id_name]).astype(np.int64)
        ids.append(i)
        pts.append(np.asarray(m.points))
        spds.append(np.linalg.norm(v, axis=1))
        luts.append(dict(zip(i.tolist(), range(len(i)))))
    return ids, pts, spds, luts


def _gather_trails(luts, pts, spds, sel_ids, f0, f1):
    """帧区间 [f0, f1] 内选中颗粒的轨迹段；缺失点 NaN，随后前向填充。"""
    L = f1 - f0 + 1
    seg_pts = np.full((len(sel_ids), L, 3), np.nan)
    seg_spd = np.full((len(sel_ids), L), np.nan)
    for fi in range(f0, f1 + 1):
        lut = luts[fi]
        for k, pid in enumerate(sel_ids):
            r = lut.get(int(pid))
            if r is not None:
                seg_pts[k, fi - f0] = pts[fi][r]
                seg_spd[k, fi - f0] = spds[fi][r]
    # 前向填充：NaN 取左侧最近有效点；开头 NaN 取首个有效点（零长段不可见）
    for k in range(len(sel_ids)):
        valid = ~np.isnan(seg_spd[k])
        if not valid.any():
            seg_pts[k] = pts[f0][0]
            seg_spd[k] = spds[f0][0]
            continue
        idx = np.where(valid, np.arange(L), -1)
        idx = np.maximum.accumulate(idx)
        idx[idx < 0] = np.argmax(valid)
        seg_pts[k] = seg_pts[k][idx]
        seg_spd[k] = seg_spd[k][idx]
    return seg_pts, seg_spd


def _trail_polydata(seg_pts, seg_spd):
    """折线 PolyData：每颗一条 L 点折线，speed 作为点标量。"""
    n_sel, L, _ = seg_pts.shape
    pd = pv.PolyData(seg_pts.reshape(-1, 3))
    cell = np.empty((n_sel, L + 1), dtype=np.int64)
    cell[:, 0] = L
    cell[:, 1:] = np.arange(n_sel * L).reshape(n_sel, L)
    pd.lines = cell.ravel()
    pd["speed"] = seg_spd.reshape(-1)
    return pd


def render_trails(cfg, meta, walls, ffmpeg):
    frames = meta.frames
    n = len(frames)
    base = f"{cfg.output.name}_trails"
    tc = cfg.trails

    m0 = io.load_mesh(frames[0][1], cfg.particles.stride)
    id_name = cfg.trails.id_array
    if id_name not in m0.point_data:
        id_name = io._find_array(m0, ID_CANDIDATES)
        if id_name is None:
            raise ValueError(f"trails mode needs an id array (tried {ID_CANDIDATES}). "
                             f"Available: {list(m0.point_data.keys())}")

    ids, pts, spds, luts = _load_tracks(cfg, meta, id_name)
    cat = np.concatenate(spds)
    clim = (float(np.percentile(cat, 1.0)), float(np.percentile(cat, 99.0)))
    sel = np.unique(ids[0])[::tc.every]
    sel_st = np.unique(ids[0])[::tc.static_every]
    print(f"[trails] {n} frames | clim={tuple(round(c, 4) for c in clim)} | "
          f"trails: {len(sel)} (anim) / {len(sel_st)} (static)")

    ap = np.concatenate(pts)
    bounds = (float(ap[:, 0].min()), float(ap[:, 0].max()),
              float(ap[:, 1].min()), float(ap[:, 1].max()),
              float(ap[:, 2].min()), float(ap[:, 2].max()))
    cam = CameraPlan(cfg.camera, bounds)
    radius_source = meta.radius_source
    if radius_source is None:   # 无 radius 字段：灰点大小取域尺寸的 1%
        ext = max(bounds[1] - bounds[0], bounds[3] - bounds[2], bounds[5] - bounds[4])
        radius_source = ("constant", 0.01 * ext)

    bg = "white" if cfg.render.background == "transparent" else cfg.render.background
    transparent = cfg.render.background == "transparent"
    show_t = cfg.render.show_time or cfg.render.dt is not None
    title = f"Speed ({cfg.scalar.unit})" if cfg.scalar.unit else "Speed"

    def new_plotter():
        pl = pv.Plotter(off_screen=cfg.output.off_screen, window_size=cfg.render.resolution)
        pl.set_background(bg)
        if cfg.render.show_axes:
            pl.add_axes()
        return pl

    def add_walls(pl, ts):
        for mesh, wc in walls.resolve(ts):
            pl.add_mesh(mesh, color=wc.color, opacity=wc.opacity, lighting=False)

    # ---- 1. 静态总览：全时段完整轨迹 ----
    pl = new_plotter()
    add_walls(pl, frames[-1][0])
    seg_pts, seg_spd = _gather_trails(luts, pts, spds, sel_st, 0, n - 1)
    pl.add_mesh(_trail_polydata(seg_pts, seg_spd), scalars="speed",
                cmap=cfg.scalar.cmap, clim=clim, line_width=tc.static_line_width)
    if cfg.render.show_scalar_bar:
        pl.add_scalar_bar(title=title, n_labels=5, color="black", vertical=True,
                          position_x=0.86, position_y=0.12, width=0.06, height=0.5)
    apply_state(pl, cam.state(0))
    static_png = os.path.join(cfg.output.dir, f"{base}_static.png")
    pl.screenshot(static_png, transparent_background=transparent)
    pl.close()

    # ---- 2. 滑窗轨迹动画 ----
    pl = new_plotter()
    add_walls(pl, frames[0][0])
    ttext = pl.add_text(utils.time_text(cfg, frames[0][0]) if show_t else "",
                        position="upper_left", font_size=12, color="black")

    fdir = os.path.join(cfg.output.dir, "_frames_trails")
    shutil.rmtree(fdir, ignore_errors=True)
    os.makedirs(fdir, exist_ok=True)
    pad = max(4, len(str(n)))
    W = min(tc.window, n)

    for i, (ts, path) in enumerate(frames):
        m = io.load_mesh(path, cfg.particles.stride)
        cloud = pv.PolyData(np.asarray(m.points))
        cloud["radius"] = _radius_values(m, radius_source)
        seg_pts, seg_spd = _gather_trails(luts, pts, spds, sel, max(0, i - W + 1), i)
        add_walls(pl, ts)
        pl.remove_actor("dots")
        a = pl.add_mesh(cloud, color=tc.dot_color, style="points_gaussian",
                        emissive=False, render_points_as_spheres=True,
                        show_scalar_bar=False, name="dots")
        a.mapper.scale_array = "radius"
        a.mapper.scale_factor = tc.dot_scale
        pl.remove_actor("trails")
        pl.add_mesh(_trail_polydata(seg_pts, seg_spd), scalars="speed",
                    cmap=cfg.scalar.cmap, clim=clim, line_width=tc.line_width,
                    show_scalar_bar=False, name="trails")
        if i == 0 and cfg.render.show_scalar_bar:
            pl.add_scalar_bar(title=title, n_labels=5, color="black", vertical=True,
                              position_x=0.86, position_y=0.12, width=0.06, height=0.5)
        if show_t:
            ttext.set_text("upper_left", utils.time_text(cfg, ts))
        apply_state(pl, cam.state(0))   # 加完所有 actor 再定相机，与 color 模式一致
        pl.screenshot(os.path.join(fdir, f"frame_{i:0{pad}d}.png"),
                      transparent_background=transparent)
    pl.close()

    produced = [static_png]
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
    if not cfg.output.keep_frames:
        shutil.rmtree(fdir, ignore_errors=True)
    return produced
