"""End-to-end + correctness tests for pyvista-dem-render.

Run from anywhere:  python tests/test_render.py

Checks:
  1. camera convention: +x view -> forward -x, up +z, screen-right +y
  2. per-particle radius: rendered diameter scales 1:2:4 (via the real renderer)
  3. full pipeline: MP4 + GIF + repro files are produced headlessly
"""

import copy
import os
import shutil
import sys
import tempfile

import numpy as np
import pyvista as pv
from PIL import Image
from scipy import ndimage

_TOOL_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _TOOL_DIR not in sys.path:
    sys.path.insert(0, _TOOL_DIR)

from pyvista_dem_render import config as cfgmod
from pyvista_dem_render import camera as cammod
from pyvista_dem_render import renderer, render_dem
from pyvista_dem_render.tests.make_synthetic import make_dataset

BOUNDS = (-1.0, 1.0, -1.0, 1.0, -1.0, 1.0)


def test_camera_orientation():
    for view, exp_fwd, exp_up, exp_right in [
        ("+x", (-1, 0, 0), (0, 0, 1), (0, 1, 0)),
        ("-x", (1, 0, 0), (0, 0, 1), (0, -1, 0)),
        ("+y", (0, -1, 0), (0, 0, 1), (-1, 0, 0)),
        ("-y", (0, 1, 0), (0, 0, 1), (1, 0, 0)),
        ("+z", (0, 0, -1), (0, 1, 0), (1, 0, 0)),
        ("-z", (0, 0, 1), (0, 1, 0), (-1, 0, 0)),
    ]:
        c = cfgmod.default_config().camera
        c.view = view
        st = cammod.CameraPlan(c, BOUNDS).state(0.0)
        fwd = st.focal_point - st.position
        fwd = fwd / np.linalg.norm(fwd)
        right = np.cross(fwd, st.view_up)
        right = right / np.linalg.norm(right)
        assert np.allclose(fwd, exp_fwd, atol=1e-3), f"{view} fwd={fwd}"
        assert np.allclose(st.view_up, exp_up, atol=1e-3), f"{view} up={st.view_up}"
        assert np.allclose(right, exp_right, atol=1e-3), f"{view} right={right}"
    print("  PASS: camera convention (default +x: forward -x, up +z, right +y)")


def _blob_diameters(dark):
    thr = dark.max() * 0.5
    lab, n = ndimage.label(dark > thr)
    if n == 0:
        return []
    out = []
    for s in ndimage.find_objects(lab):
        if s is None:
            continue
        ys, xs = s
        out.append((ys.start, max(xs.stop - xs.start, ys.stop - ys.start)))
    out.sort()
    return [d for _, d in out]


def test_radius_scaling():
    # three markers radius 0.1 / 0.2 / 0.4 along y -> diameters 1 : 2 : 4
    pts = np.array([[0, -1.5, 0], [0, -0.5, 0], [0, 0.5, 0]], float)
    radii = np.array([0.1, 0.2, 0.4], float)
    mesh = pv.PolyData(pts)
    mesh["radius"] = radii
    mesh["velocity"] = np.ones((3, 3))   # magnitude ~1.732

    d = tempfile.mkdtemp(prefix="pdr_rad_")
    vtkp = os.path.join(d, "particle_0000.vtk")
    mesh.save(vtkp)
    cfg = cfgmod.default_config()
    cfg.particles.pattern = vtkp
    cfg.render.resolution = [800, 800]
    cfg.render.show_scalar_bar = False
    cfg.camera.view = "+x"
    cfg.scalar.cmap = "Reds"
    cfg.scalar.clim.mode = "manual"
    cfg.scalar.clim.min, cfg.scalar.clim.max = 0.0, 2.0   # -> dark red, measurable
    cfg.output.dir = d
    meta = render_dem.prescan(cfg)
    r = renderer.AnimationRenderer(cfg, meta, renderer.WallManager([]))
    r.build()
    r.run_pass(cammod.CameraPlan(cfg.camera, meta.bounds), d)
    r.close()
    dark = 255.0 - np.array(Image.open(os.path.join(d, "frame_0000.png")).convert("RGB"))[:, :, 0].astype(float)
    shutil.rmtree(d, ignore_errors=True)

    diams = sorted(_blob_diameters(dark), reverse=True)   # biggest (r=0.4) first
    assert len(diams) == 3, f"expected 3 markers, got {len(diams)}"
    d0, d1, d2 = diams
    assert abs(d0 / d1 - 2.0) < 0.35, f"radius 0.4/0.2 ratio off: {d0}/{d1}"
    assert abs(d1 / d2 - 2.0) < 0.35, f"radius 0.2/0.1 ratio off: {d1}/{d2}"
    assert abs(d0 / d2 - 4.0) < 0.6, f"radius 0.4/0.1 ratio off: {d0}/{d2}"
    print(f"  PASS: radius scaling 1:2:4 (diameters {diams})")


def test_color_updates():
    # frame 0 velocity magnitude 0 -> jet blue; frame 1 magnitude 10 -> jet red.
    # The mapper must re-resolve __scalar__ every frame, not keep frame 0's color.
    d = tempfile.mkdtemp(prefix="pdr_col_")
    try:
        pts = np.array([[0.0, 0.0, 0.0], [0.5, 0.0, 0.0]], float)
        radius = np.array([0.3, 0.3], float)
        for i, mag in enumerate([0.0, 10.0]):
            m = pv.PolyData(pts)
            m["radius"] = radius
            m["velocity"] = np.array([[mag, 0, 0], [mag, 0, 0]], float)
            m.save(os.path.join(d, f"particle_{i:04d}.vtk"))

        cfg = cfgmod.default_config()
        cfg.particles.pattern = os.path.join(d, "particle_*.vtk")
        cfg.render.resolution = [800, 800]
        cfg.render.show_scalar_bar = False
        cfg.camera.view = "+x"
        cfg.scalar.cmap = "jet"
        cfg.scalar.clim.mode = "manual"
        cfg.scalar.clim.min, cfg.scalar.clim.max = 0.0, 10.0
        cfg.output.dir = d
        meta = render_dem.prescan(cfg)
        r = renderer.AnimationRenderer(cfg, meta, renderer.WallManager([]))
        r.build()
        r.run_pass(cammod.CameraPlan(cfg.camera, meta.bounds), d)
        r.close()

        def mean_rgb(path):
            img = np.array(Image.open(path).convert("RGB"), float)
            mask = (img[:, :, 0] < 250) | (img[:, :, 2] < 250)
            return img[mask].mean(axis=0) if mask.any() else np.array([255, 255, 255])

        c0 = mean_rgb(os.path.join(d, "frame_0000.png"))
        c1 = mean_rgb(os.path.join(d, "frame_0001.png"))
        assert c0[2] > c0[0], f"frame0 should be blue-ish, got {c0}"
        assert c1[0] > c1[2], f"frame1 should be red-ish, got {c1}"
        assert abs(c1[0] - c0[0]) > 20 or abs(c1[2] - c0[2]) > 20, \
            f"particle color did not update: f0={c0} f1={c1}"
        print(f"  PASS: per-frame color update (f0={c0.round(1)} -> f1={c1.round(1)})")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_end_to_end():
    tmp = tempfile.mkdtemp(prefix="pdr_e2e_")
    try:
        data = make_dataset(os.path.join(tmp, "data"), n_frames=5, n_particles=200)
        cfg = cfgmod.default_config()
        cfg.particles.pattern = os.path.join(data, "particle_*.vtk")
        cfg.walls = [
            cfgmod.WallConfig(pattern=os.path.join(data, "wall_box.stl"), dynamic=False),
            cfgmod.WallConfig(pattern=os.path.join(data, "wall_moving_*.stl"),
                              dynamic=True, sync="hold_last"),
        ]
        cfg.output.dir = os.path.join(tmp, "render")
        cfg.render.resolution = [640, 360]
        cfg.render.fps = 10
        produced = render_dem.render(cfg)

        exts = {os.path.splitext(p)[1] for p in produced}
        assert ".mp4" in exts and ".gif" in exts, f"missing outputs: {produced}"
        for p in produced:
            assert os.path.getsize(p) > 1000, f"output too small: {p}"
        assert os.path.exists(os.path.join(cfg.output.dir, "render_config_used.yaml"))
        assert os.path.exists(os.path.join(cfg.output.dir, "render_log.txt"))
        print(f"  PASS: end-to-end produced {[os.path.basename(p) for p in produced]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_vector_and_trails_modes():
    # mode=vector / mode=trails 走同一 CLI render()，产出 *_vector / *_trails 文件
    tmp = tempfile.mkdtemp(prefix="pdr_vt_")
    try:
        data = make_dataset(os.path.join(tmp, "data"), n_frames=5, n_particles=80)
        cfg = cfgmod.default_config()
        cfg.particles.pattern = os.path.join(data, "particle_*.vtk")
        cfg.output.dir = os.path.join(tmp, "render")
        cfg.render.resolution = [480, 270]
        cfg.render.fps = 5
        cfg.output.gif = False                      # 冒烟测试只要 mp4+png，快点
        cfg.trails.every, cfg.trails.static_every = 2, 4
        cfg.trails.window = 3

        cfg.mode = "vector"
        vec = render_dem.render(cfg)
        names = [os.path.basename(p) for p in vec]
        assert any("animation_vector.mp4" in n for n in names), names
        assert any("_vector_f000" in n for n in names), names

        cfg.mode = "trails"
        tr = render_dem.render(cfg)
        names = [os.path.basename(p) for p in tr]
        assert any("animation_trails.mp4" in n for n in names), names
        assert any("animation_trails_static.png" in n for n in names), names
        for p in vec + tr:
            assert os.path.getsize(p) > 1000, f"output too small: {p}"
        print(f"  PASS: vector/trails modes ({len(vec) + len(tr)} files)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    test_camera_orientation()
    test_radius_scaling()
    test_color_updates()
    test_end_to_end()
    test_vector_and_trails_modes()
    print("ALL TESTS PASSED")
