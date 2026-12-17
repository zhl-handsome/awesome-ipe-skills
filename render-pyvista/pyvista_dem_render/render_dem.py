#!/usr/bin/env python
"""pyvista-dem-render CLI.

Examples
--------
    python render_dem.py inspect particle_0001.vtk
    python render_dem.py --particles "output/particle*.vtk" --walls "output/wall*.stl" --output render/
    python render_dem.py --config examples/render_config.yaml
    python render_dem.py --particles "result/*.vtk" --view +x --scalar velocity --cmap jet
"""

import argparse
import copy
import os
import shutil
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.dirname(_HERE)
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

from pyvista_dem_render import config as cfgmod
from pyvista_dem_render import io, utils
from pyvista_dem_render import camera as cammod
from pyvista_dem_render import trails as trailsmod
from pyvista_dem_render import vector as vectormod
from pyvista_dem_render.renderer import AnimationRenderer, WallManager


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser():
    p = argparse.ArgumentParser(description="DEM result visualization (PyVista/VTK)")
    sub = p.add_subparsers(dest="command")
    insp = sub.add_parser("inspect", help="inspect a DEM result file")
    insp.add_argument("file")

    p.add_argument("--config", help="YAML config file")
    p.add_argument("--mode", choices=["color", "vector", "trails"],
                   help="color=速度着色动画(默认) vector=速度矢量 trails=颗粒轨迹")
    p.add_argument("--factor", type=float, help="[vector] 箭头长度 = |v|*factor")
    p.add_argument("--every", type=int, help="[trails] 动画轨迹每 N 颗取 1")
    p.add_argument("--static-every", type=int, dest="static_every",
                   help="[trails] 静态总览每 N 颗取 1")
    p.add_argument("--window", type=int, help="[trails] 滑窗帧数 (=Max Track Length)")
    p.add_argument("--particles", help="dir, glob, or single particle file")
    p.add_argument("--walls", action="append", default=None, help="wall pattern (repeatable)")
    p.add_argument("--output", help="output directory")
    p.add_argument("--view", help="+x -x +y -y +z -z isometric")
    p.add_argument("--projection", choices=["parallel", "perspective"])
    p.add_argument("--zoom", type=float)
    p.add_argument("--scalar", help="scalar/vector array to color by")
    p.add_argument("--radius-array", help="explicit radius array name")
    p.add_argument("--constant-radius", type=float)
    p.add_argument("--radius-scale", type=float)
    p.add_argument("--render-mode", choices=["gaussian", "sphere"])
    p.add_argument("--cmap")
    p.add_argument("--clim", nargs=2, type=float, metavar=("MIN", "MAX"))
    p.add_argument("--resolution", nargs=2, type=int, metavar=("W", "H"))
    p.add_argument("--fps", type=float)
    p.add_argument("--start", type=int)
    p.add_argument("--end", type=int)
    p.add_argument("--stride", type=int)
    p.add_argument("--background", choices=["white", "black", "transparent"])
    p.add_argument("--camera-mode", dest="camera_mode",
                   choices=["fixed", "orbit", "pan", "dolly", "follow", "keyframes"])
    p.add_argument("--preset", choices=["scientific", "turntable", "scientific_intro", "cinematic"])
    p.add_argument("--presentation", action="store_true", default=None)
    p.add_argument("--no-gif", action="store_true")
    p.add_argument("--no-mp4", action="store_true")
    p.add_argument("--show-axes", action="store_true", default=None)
    return p


def apply_cli(cfg, args):
    if args.mode:
        cfg.mode = args.mode
    if args.factor is not None:
        cfg.vector.factor = args.factor
    if args.every is not None:
        cfg.trails.every = args.every
    if args.static_every is not None:
        cfg.trails.static_every = args.static_every
    if args.window is not None:
        cfg.trails.window = args.window
    if args.particles:
        cfg.particles.pattern = args.particles
    if args.walls:
        cfg.walls = [cfgmod.WallConfig(pattern=w, dynamic=True, sync="hold_last") for w in args.walls]
    if args.output:
        cfg.output.dir = args.output
    if args.view:
        cfg.camera.view = args.view
    if args.projection:
        cfg.camera.projection = args.projection
    if args.zoom is not None:
        cfg.camera.zoom = args.zoom
    if args.scalar:
        cfg.scalar.array = args.scalar
    if args.radius_array:
        cfg.particles.radius_array = args.radius_array
    if args.constant_radius is not None:
        cfg.particles.constant_radius = args.constant_radius
    if args.radius_scale is not None:
        cfg.particles.radius_scale = args.radius_scale
    if args.render_mode:
        cfg.particles.render_mode = args.render_mode
    if args.cmap:
        cfg.scalar.cmap = args.cmap
    if args.clim:
        cfg.scalar.clim.mode = "manual"
        cfg.scalar.clim.min, cfg.scalar.clim.max = args.clim
    if args.resolution:
        cfg.render.resolution = args.resolution
    if args.fps:
        cfg.render.fps = args.fps
    if args.start is not None:
        cfg.render.start_frame = args.start
    if args.end is not None:
        cfg.render.end_frame = args.end
    if args.stride:
        cfg.render.frame_stride = args.stride
    if args.background:
        cfg.render.background = args.background
    if args.camera_mode:
        cfg.camera.mode = args.camera_mode
    if args.preset:
        cfg.camera.preset = args.preset
    if args.presentation is not None:
        cfg.output.presentation = args.presentation
    if args.no_gif:
        cfg.output.gif = False
    if args.no_mp4:
        cfg.output.mp4 = False
    if args.show_axes is not None:
        cfg.render.show_axes = args.show_axes
    return cfg


# --------------------------------------------------------------------------- #
# Pre-scan
# --------------------------------------------------------------------------- #
def detect_radius_source(cfg, mesh):
    if cfg.particles.radius_array and cfg.particles.radius_array != "auto":
        name = cfg.particles.radius_array
        if name not in mesh.point_data:
            raise ValueError(f"radius array '{name}' not found. Available: {list(mesh.point_data.keys())}")
        return ("array", name)
    rname = io._find_array(mesh, io.RADIUS_CANDIDATES)
    if rname:
        return ("array", rname)
    dname = io._find_array(mesh, io.DIAMETER_CANDIDATES)
    if dname:
        return ("diameter", dname)
    if cfg.particles.constant_radius is not None:
        return ("constant", cfg.particles.constant_radius)
    return None


def prescan(cfg):
    paths = io.discover_files(cfg.particles.pattern, io.PARTICLE_EXTS)
    if not paths:
        raise ValueError(f"No particle files found for pattern: {cfg.particles.pattern}")
    frames = io.parse_frames(paths, cfg.particles.timestep_regex)
    if not frames:
        raise ValueError("Could not determine timesteps from particle filenames. "
                         "Set particles.timestep_regex (e.g. '(?P<ts>\\d+)') or rename files.")
    frames = frames[cfg.render.start_frame or 0: cfg.render.end_frame]
    frames = frames[:: cfg.render.frame_stride]
    if not frames:
        raise ValueError("No frames remain after start/end/stride selection")

    mesh0 = io.load_mesh(frames[0][1], cfg.particles.stride)
    radius_source = detect_radius_source(cfg, mesh0)
    velocity_name = io.detect_velocity(mesh0)[0]
    scalar_array = cfg.scalar.array if cfg.scalar.array != "auto" else velocity_name
    if scalar_array is None:
        raise ValueError(f"No velocity array found and no scalar specified. "
                         f"Available arrays: {list(mesh0.point_data.keys())}")
    _, label = io.compute_scalar_values(mesh0, scalar_array, cfg.scalar.mode, cfg.scalar.component)

    all_bounds, scalar_values = [], []
    for ts, path in frames:
        mesh = io.load_mesh(path, cfg.particles.stride)
        all_bounds.append(mesh.bounds)
        vals, _ = io.compute_scalar_values(mesh, scalar_array, cfg.scalar.mode, cfg.scalar.component)
        scalar_values.append(vals)
    bounds = (min(b[0] for b in all_bounds), max(b[1] for b in all_bounds),
              min(b[2] for b in all_bounds), max(b[3] for b in all_bounds),
              min(b[4] for b in all_bounds), max(b[5] for b in all_bounds))
    clim = utils.compute_clim(scalar_values, cfg.scalar.clim)

    print(f"[info] {len(frames)} frames | scalar={scalar_array} | "
          f"clim={tuple(round(c, 4) for c in clim)} | radius={radius_source}")
    return io.ScanResult(frames=frames, n_frames=len(frames), radius_source=radius_source,
                         velocity_name=velocity_name, scalar_array=scalar_array,
                         scalar_label=label, clim=clim, bounds=bounds)


# --------------------------------------------------------------------------- #
# Render + encode
# --------------------------------------------------------------------------- #
def render(cfg):
    t0 = time.time()
    ffmpeg = utils.require_ffmpeg()
    meta = prescan(cfg)
    walls = WallManager(cfg.walls)
    os.makedirs(cfg.output.dir, exist_ok=True)

    if cfg.mode == "vector":
        produced = vectormod.render_vector(cfg, meta, walls, ffmpeg)
        write_repro(cfg, meta, produced, time.time() - t0)
        return produced
    if cfg.mode == "trails":
        produced = trailsmod.render_trails(cfg, meta, walls, ffmpeg)
        write_repro(cfg, meta, produced, time.time() - t0)
        return produced

    passes = [("scientific", cfg.camera, cfg.output.name)]
    if cfg.output.presentation:
        pcam = copy.deepcopy(cfg.camera)
        pcam.preset = cfg.output.presentation_preset
        passes.append(("presentation", pcam, cfg.output.name + "_presentation"))

    renderer = AnimationRenderer(cfg, meta, walls)
    renderer.build()
    produced = []
    for kind, cam_cfg, base_name in passes:
        plan = cammod.CameraPlan(cam_cfg, meta.bounds)
        frames_dir = os.path.join(cfg.output.dir, f"_frames_{kind}")
        os.makedirs(frames_dir, exist_ok=True)
        pattern = renderer.run_pass(plan, frames_dir)
        if cfg.output.mp4:
            out = os.path.join(cfg.output.dir, f"{base_name}.mp4")
            utils.encode_mp4(ffmpeg, frames_dir, out, cfg.render.fps, pattern)
            produced.append(out)
        if cfg.output.gif:
            out = os.path.join(cfg.output.dir, f"{base_name}.gif")
            utils.encode_gif(ffmpeg, frames_dir, out, cfg.render.fps, cfg.output.gif_fps,
                             cfg.output.gif_width, cfg.output.gif_frame_stride, pattern)
            produced.append(out)
        if not cfg.output.keep_frames:
            shutil.rmtree(frames_dir, ignore_errors=True)

    renderer.close()
    write_repro(cfg, meta, produced, time.time() - t0)
    return produced


def write_repro(cfg, meta, produced, elapsed):
    out = cfg.output.dir
    cfgmod.save_config(cfg, os.path.join(out, "render_config_used.yaml"))
    utils.write_log(os.path.join(out, "render_log.txt"), {
        "timestamp": utils.now_str(),
        **utils.version_info(),
        "mode": cfg.mode,
        "particle_pattern": cfg.particles.pattern,
        "particle_files": len(meta.frames),
        "frames": meta.n_frames,
        "scalar": meta.scalar_array,
        "scalar_label": meta.scalar_label,
        "clim": list(meta.clim),
        "radius_array": meta.radius_source,
        "velocity_array": meta.velocity_name,
        "particle_render_mode": cfg.particles.render_mode,
        "radius_scale": cfg.particles.radius_scale,
        "camera_mode": cfg.camera.mode,
        "camera_view": cfg.camera.view,
        "projection": cfg.camera.projection,
        "resolution": cfg.render.resolution,
        "fps": cfg.render.fps,
        "wall_patterns": [w.pattern for w in cfg.walls],
        "outputs": produced,
        "elapsed_seconds": round(elapsed, 2),
    })


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command == "inspect":
        print(io.inspect_file(args.file))
        return 0
    cfg = cfgmod.default_config()
    if args.config:
        cfg = cfgmod.load_config(args.config)
    apply_cli(cfg, args)
    if not cfg.particles.pattern:
        build_parser().error("provide --particles or --config")
    for out in render(cfg):
        print(f"[output] {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
