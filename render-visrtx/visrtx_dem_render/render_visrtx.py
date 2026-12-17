#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Render DEM particle frames with NVIDIA VisRTX through the ANARI C API.

Geometry is described directly in ANARI (no triangulated spheres):
    particles -> geometry "sphere"  (vertex.position / vertex.radius)
    walls     -> geometry "triangle" (vertex.position / primitive.index)

The ANARI library shipped with ParaView is used, so no VisRTX SDK install is needed.

Examples
--------
    python render_visrtx.py --case case-couple --step 3240000 --out still.png
    python render_visrtx.py --case case-couple --step 3240000 --res 1920 1080 \
        --samples 16 --ssaa 2 --out still.png
    python render_visrtx.py --case case-couple --step 3160000 --frames 5   # benchmark
"""
from __future__ import annotations

import argparse
import ctypes as C
import glob
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------------------
# ANARI 0.15 enum values (generated from the Khronos SDK commit bundled by
# ParaView 6.2).  If the ANARI version changes, regenerate anari_enums.h and
# update these numbers.
# ---------------------------------------------------------------------------
AT = dict(
    BOOL=103, DATA_TYPE=100, STRING=101, ARRAY1D=504,
    CAMERA=507, FRAME=508, GEOMETRY=509, LIGHT=512,
    MATERIAL=513, RENDERER=514, SURFACE=515, WORLD=519,
    UINT32=1020, UINT32_VEC2=1021, UINT32_VEC3=1022,
    FLOAT32=1068, FLOAT32_VEC3=1070, FLOAT32_VEC4=1071,
    UFIXED8_RGBA_SRGB=2003,
)

PARAVIEW_CANDIDATES = [
    r"D:\Program Files\ParaView 6.2.0\bin",
    r"C:\Program Files\ParaView 6.2.0\bin",
    r"D:\Program Files\ParaView 6.1.0\bin",
    r"C:\Program Files\ParaView 6.1.0\bin",
]


def find_paraview_bin(explicit: str | None = None) -> Path:
    cands = [explicit] if explicit else []
    cands += [os.environ.get("PARAVIEW_BIN", ""), *PARAVIEW_CANDIDATES]
    for c in cands:
        if not c:
            continue
        p = Path(c)
        if (p / "anari.dll").exists() and (p / "anari_library_visrtx.dll").exists():
            return p
    raise SystemExit(
        "找不到 ParaView 的 anari.dll / anari_library_visrtx.dll。\n"
        "用 --paraview-bin 指定，或设置环境变量 PARAVIEW_BIN。")


class Anari:
    """Minimal ANARI C API wrapper (visrtx device)."""

    def __init__(self, libdir: Path, library: str = "visrtx"):
        os.environ["PATH"] = str(libdir) + ";" + os.environ.get("PATH", "")
        if hasattr(os, "add_dll_directory"):
            os.add_dll_directory(str(libdir))
        self.lib = C.CDLL(str(Path(libdir) / "anari.dll"))
        self._keep = []
        self.logs = []
        self._proto()

        def _cb(user, dev, src, src_type, sev, code, msg):
            s = (msg or b"").decode("utf-8", "replace")
            if "OptiX message" in s or "PTX Compile" in s:
                return
            if sev <= 3:
                self.logs.append((sev, s))

        self._cb = self.STATUS(_cb)
        self.library = self.lib.anariLoadLibrary(library.encode(), self._cb, None)
        if not self.library:
            raise RuntimeError("anariLoadLibrary failed")
        self.device = self.lib.anariNewDevice(self.library, b"default")
        if not self.device:
            raise RuntimeError("anariNewDevice failed")

    def _proto(self):
        L = self.lib
        self.STATUS = C.CFUNCTYPE(None, C.c_void_p, C.c_void_p, C.c_void_p,
                                  C.c_int, C.c_int, C.c_int, C.c_char_p)
        for name, res, args in [
            ("anariLoadLibrary", C.c_void_p, [C.c_char_p, self.STATUS, C.c_void_p]),
            ("anariNewDevice", C.c_void_p, [C.c_void_p, C.c_char_p]),
            ("anariNewGeometry", C.c_void_p, [C.c_void_p, C.c_char_p]),
            ("anariNewMaterial", C.c_void_p, [C.c_void_p, C.c_char_p]),
            ("anariNewSurface", C.c_void_p, [C.c_void_p]),
            ("anariNewWorld", C.c_void_p, [C.c_void_p]),
            ("anariNewCamera", C.c_void_p, [C.c_void_p, C.c_char_p]),
            ("anariNewRenderer", C.c_void_p, [C.c_void_p, C.c_char_p]),
            ("anariNewFrame", C.c_void_p, [C.c_void_p]),
            ("anariNewLight", C.c_void_p, [C.c_void_p, C.c_char_p]),
            ("anariNewArray1D", C.c_void_p, [C.c_void_p, C.c_void_p, C.c_void_p,
                                             C.c_void_p, C.c_int, C.c_uint64, C.c_uint64]),
        ]:
            f = getattr(L, name)
            f.restype = res
            f.argtypes = args
        L.anariSetParameter.argtypes = [C.c_void_p, C.c_void_p, C.c_char_p, C.c_int, C.c_void_p]
        L.anariCommitParameters.argtypes = [C.c_void_p, C.c_void_p]
        L.anariRenderFrame.argtypes = [C.c_void_p, C.c_void_p]
        L.anariFrameReady.restype = C.c_int
        L.anariFrameReady.argtypes = [C.c_void_p, C.c_void_p, C.c_int]
        L.anariMapFrame.restype = C.c_void_p
        L.anariMapFrame.argtypes = [C.c_void_p, C.c_void_p, C.c_char_p,
                                    C.POINTER(C.c_uint32), C.POINTER(C.c_uint32),
                                    C.POINTER(C.c_int)]
        L.anariUnmapFrame.argtypes = [C.c_void_p, C.c_void_p, C.c_char_p]
        L.anariRelease.argtypes = [C.c_void_p, C.c_void_p]

    # ---- helpers ---------------------------------------------------------
    def array1d(self, data: np.ndarray, enum: int, keep: bool = True):
        data = np.ascontiguousarray(data)
        if keep:
            self._keep.append(data)
        a = self.lib.anariNewArray1D(self.device, data.ctypes.data, None, None,
                                     enum, data.shape[0], 0)
        if not a:
            raise RuntimeError(f"anariNewArray1D failed (enum {enum})")
        return a

    def set(self, obj, name, enum, value):
        if isinstance(value, np.ndarray):
            self._keep.append(value)
            ptr = value.ctypes.data
        else:
            self._keep.append(value)
            ptr = C.cast(C.byref(value), C.c_void_p)
        self.lib.anariSetParameter(self.device, obj, name.encode(), enum, ptr)

    def set_obj(self, obj, name, enum, handle):
        h = C.c_void_p(handle)
        self._keep.append(h)
        self.lib.anariSetParameter(self.device, obj, name.encode(), enum,
                                   C.cast(C.byref(h), C.c_void_p))

    def set_string(self, obj, name, value):
        b = C.c_char_p(value.encode())
        self._keep.append(b)
        self.lib.anariSetParameter(self.device, obj, name.encode(), AT["STRING"], b)

    def commit(self, obj):
        self.lib.anariCommitParameters(self.device, obj)


# ---------------------------------------------------------------------------
# I/O
# ---------------------------------------------------------------------------
def read_particles(path: Path):
    """Legacy ASCII VTK -> (positions, radius, type). Only 3 blocks are parsed."""
    data = path.read_bytes()
    i = data.find(b"POINTS ")
    if i < 0:
        raise SystemExit(f"{path}: not a legacy VTK")
    j = data.find(b"\n", i)
    n = int(data[i + 7:j].split()[0])
    end = data.find(b"\nPOINT_DATA", j)
    pts = np.fromstring(data[j + 1:end], sep=" ", count=3 * n,
                        dtype=np.float32).reshape(n, 3)

    def scalar(name):
        k = data.find(b"\nSCALARS " + name.encode() + b" ")
        if k < 0:
            raise SystemExit(f"{path}: missing SCALARS {name}")
        h = data.find(b"\n", k + 1)
        h = data.find(b"\n", h + 1)
        e = min([x for x in (data.find(b"\nSCALARS ", h + 1),
                             data.find(b"\nVECTORS ", h + 1),
                             data.find(b"\nPOINT_DATA ", h + 1)) if x > 0] or [len(data)])
        return np.fromstring(data[h + 1:e], sep=" ", count=n, dtype=np.float32)

    return pts, scalar("radius"), scalar("type")


def read_stl_triangles(path: Path, view_dir):
    """STL -> (points, indices) with winding flipped to face the camera.

    DEMMS walls are zero-thickness shells with inconsistent winding; geometric
    shading then produces black patches. Aligning the winding with the camera
    (plus cullTriangleBackfaces) fixes it.
    """
    import pyvista as pv
    m = pv.read(str(path)).triangulate()
    pts = np.asarray(m.points, np.float32)
    faces = m.faces.reshape(-1, 4)[:, 1:].astype(np.uint32).copy()
    p0, p1, p2 = pts[faces[:, 0]], pts[faces[:, 1]], pts[faces[:, 2]]
    nrm = np.cross(p1 - p0, p2 - p0)
    facing = nrm @ np.asarray(view_dir, np.float32) > 0   # normal points away from camera
    faces[facing] = faces[facing][:, [0, 2, 1]]
    return pts, faces


def read_flow_field(path: Path):
    """static-flow.vtk (POLYDATA) -> (points, vectors)."""
    data = path.read_bytes()
    i = data.find(b"POINTS ")
    j = data.find(b"\n", i)
    n = int(data[i + 7:j].split()[0])
    k = data.find(b"\nVECTORS gas_velocity")
    if k < 0:
        k = data.find(b"\nVECTORS ")
    k = data.find(b"\n", k + 1)
    end = min([x for x in (data.find(b"\nSCALARS ", k + 1),
                           data.find(b"\nPOINT_DATA ", k + 1),
                           data.find(b"\nCELL_DATA ", k + 1)) if x > 0] or [len(data)])
    pts = np.fromstring(data[j + 1:data.find(b"\nPOINT_DATA", j)],
                        sep=" ", count=3 * n, dtype=np.float32).reshape(n, 3)
    vec = np.fromstring(data[k + 1:end], sep=" ", count=3 * n,
                        dtype=np.float32).reshape(n, 3)
    return pts, vec


def sample_flow(pts, n, seed=20260825):
    """Stratified sampling so the arrows do not cluster in refined regions."""
    if n >= len(pts):
        return np.arange(len(pts))
    lo, hi = pts.min(0), pts.max(0)
    dims = np.maximum(((hi - lo) / (np.cbrt(len(pts) / n) + 1e-9)).astype(int), 1)
    dims = np.minimum(dims, 64)
    ijk = np.floor((pts - lo) / np.maximum(hi - lo, 1e-12) * dims).astype(int)
    ijk = np.clip(ijk, 0, dims - 1)
    _, inv = np.unique(ijk, axis=0, return_inverse=True)
    order = np.argsort(inv, kind="stable")
    groups = np.split(order, np.cumsum(np.bincount(inv))[:-1])
    rng = np.random.default_rng(seed)
    chosen = np.array([int(g[rng.integers(len(g))]) for g in groups])
    if len(chosen) > n:
        chosen = rng.choice(chosen, n, replace=False)
    elif len(chosen) < n:
        pool = np.setdiff1d(np.arange(len(pts)), chosen)
        chosen = np.concatenate([chosen, rng.choice(pool, n - len(chosen), replace=False)])
    return chosen


def jet_rgb(t):
    """Classic jet colormap (t in [0,1]) -> (3,) float."""
    t = np.clip(t, 0.0, 1.0)
    r = np.clip(1.5 - np.abs(4.0 * t - 3.0), 0, 1)
    g = np.clip(1.5 - np.abs(4.0 * t - 2.0), 0, 1)
    b = np.clip(1.5 - np.abs(4.0 * t - 1.0), 0, 1)
    return np.stack([r, g, b], -1)


# ---------------------------------------------------------------------------
# camera
# ---------------------------------------------------------------------------
def view_basis(view: str):
    table = {
        "+x": ((1, 0, 0), (0, 0, 1)),
        "-x": ((-1, 0, 0), (0, 0, 1)),
        "+y": ((0, 1, 0), (0, 0, 1)),
        "-y": ((0, -1, 0), (0, 0, 1)),
        "+z": ((0, 0, 1), (0, 1, 0)),      # camera below, looking +z (mirrored top view)
        "-z": ((0, 0, -1), (0, 1, 0)),     # camera above, looking -z
    }
    if view not in table:
        raise SystemExit(f"view must be one of {list(table)}")
    d, up = table[view]
    return np.array(d, np.float32), np.array(up, np.float32)


def camera_from_bounds(bounds, view: str, aspect: float, margin=1.06):
    d, up = view_basis(view)
    lo = np.array([bounds[0], bounds[2], bounds[4]], np.float64)
    hi = np.array([bounds[1], bounds[3], bounds[5]], np.float64)
    center = (lo + hi) / 2
    right = np.cross(d.astype(np.float64), up.astype(np.float64))
    right /= np.linalg.norm(right)
    upn = np.cross(right, d.astype(np.float64))
    upn /= np.linalg.norm(upn)
    corners = np.array([[x, y, z] for x in (lo[0], hi[0])
                        for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    rel = corners - center
    w = 2 * np.abs(rel @ right).max()
    h = 2 * np.abs(rel @ upn).max()
    scale = 0.5 * max(h, w / aspect) * margin
    dist = 4.0 * float(np.linalg.norm(hi - lo))
    pos = center - d.astype(np.float64) * dist
    return pos, center, upn, scale


# ---------------------------------------------------------------------------
def pick_frame(case: Path, pattern: str, step: int | None, frame_index: int | None):
    files = sorted(glob.glob(str(case / pattern)))
    if not files:
        raise SystemExit(f"no particle files: {case / pattern}")
    numbered = []
    for f in files:
        m = re.findall(r"\d+", Path(f).stem)
        if m:
            numbered.append((int(m[-1]), Path(f)))
    numbered.sort()
    if step is not None:
        for s, p in numbered:
            if s == step:
                return s, p
        raise SystemExit(f"step {step} not found")
    if frame_index is not None:
        return numbered[frame_index]
    return numbered[-1]


def list_frames(case: Path, pattern: str):
    out = []
    for f in sorted(glob.glob(str(case / pattern))):
        m = re.findall(r"\d+", Path(f).stem)
        if m:
            out.append((int(m[-1]), Path(f)))
    out.sort()
    return out


def _ffmpeg():
    _fb = (r"D:\Program Files\ffmpeg\bin\ffmpeg.exe"
           if os.name == "nt" else "/usr/bin/ffmpeg")
    return shutil.which("ffmpeg") or _fb


def encode_mp4(frames_dir: Path, pattern: str, out: Path, fps: float):
    subprocess.run([_ffmpeg(), "-y", "-framerate", str(fps),
                    "-i", str(frames_dir / pattern),
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def encode_gif(frames_dir: Path, pattern: str, out: Path, fps: float, width: int):
    """GIF whose first frame is the animation's last frame (static cover rule)."""
    files = sorted(frames_dir.glob(pattern.replace("%05d", "*")))
    seq = frames_dir / "_gifseq"
    if seq.exists():
        shutil.rmtree(seq)
    seq.mkdir()
    for i, f in enumerate([files[-1]] + files):
        dst = seq / f"seq_{i:05d}.png"
        try:
            os.link(f, dst)
        except OSError:
            shutil.copy2(f, dst)
    vf = (f"fps={fps},scale={width}:-1:flags=lanczos,"
          "split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse")
    try:
        subprocess.run([_ffmpeg(), "-y", "-framerate", str(fps),
                        "-i", str(seq / "seq_%05d.png"),
                        "-vf", vf, "-loop", "0", str(out)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        shutil.rmtree(seq, ignore_errors=True)


def draw_colorbar(im, clim, label="Gas speed |v| (m/s)"):
    from PIL import Image, ImageDraw, ImageFont
    W, H = im.size
    bar_w = max(10, int(W * 0.016))
    bar_h = int(H * 0.42)
    x0 = int(W * 0.905)
    y0 = int(H * 0.30)
    grad = np.zeros((bar_h, bar_w, 3), np.uint8)
    for j in range(bar_h):
        grad[j] = (jet_rgb(1.0 - j / max(bar_h - 1, 1)) * 255).astype(np.uint8)
    im.paste(Image.fromarray(grad), (x0, y0))
    d = ImageDraw.Draw(im)
    d.rectangle([x0, y0, x0 + bar_w, y0 + bar_h], outline=(0, 0, 0), width=1)
    try:
        f = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", max(12, int(H * 0.018)))
    except OSError:
        f = ImageFont.load_default()
    for k in range(5):
        t = k / 4
        val = clim[0] + t * (clim[1] - clim[0])
        d.text((x0 + bar_w + 6, y0 + bar_h - t * bar_h), f"{val:.1f}",
               font=f, fill=(0, 0, 0), anchor="lm")
    d.text((x0 - 8, y0 - 10), label, font=f, fill=(0, 0, 0), anchor="lb")
    return im


def save_frame(A, frame, path: Path, res, ssaa, clim=None, bar_label=None):
    fw, fh, ftype = C.c_uint32(0), C.c_uint32(0), C.c_int(0)
    ptr = A.lib.anariMapFrame(A.device, frame, b"channel.color",
                              C.byref(fw), C.byref(fh), C.byref(ftype))
    if not ptr:
        raise RuntimeError("anariMapFrame failed")
    buf = (C.c_ubyte * (fw.value * fh.value * 4)).from_address(ptr)
    img = np.frombuffer(buf, np.uint8).reshape(fh.value, fw.value, 4)[::-1, :, :3]
    A.lib.anariUnmapFrame(A.device, frame, b"channel.color")
    from PIL import Image
    im = Image.fromarray(img)
    if ssaa > 1:
        im = im.resize(tuple(res), Image.LANCZOS)
    if clim is not None:
        im = draw_colorbar(im, clim, bar_label or "Gas speed |v| (m/s)")
    im.save(path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--case", default=".", help="case directory (contains the VTK output)")
    ap.add_argument("--particles", default="output-gpu-serial/particle-*.vtk")
    ap.add_argument("--walls", default="output-gpu-serial/wall-stl-*.stl")
    ap.add_argument("--step", type=int, default=None, help="particle step to render")
    ap.add_argument("--frame-index", type=int, default=None, help="or: index in sorted frames")
    ap.add_argument("--out", default="visrtx.png")
    ap.add_argument("--paraview-bin", default=None)
    ap.add_argument("--res", type=int, nargs=2, default=(1920, 1080))
    ap.add_argument("--samples", type=int, default=16, help="spp (8-16 with denoise)")
    ap.add_argument("--ssaa", type=int, default=2, help="supersampling factor")
    ap.add_argument("--renderer", default="quality")
    ap.add_argument("--tonemap", default="aces")
    ap.add_argument("--no-denoise", action="store_true")
    ap.add_argument("--view", default="+z")
    ap.add_argument("--box", type=float, nargs=6, default=None,
                    help="xmin xmax ymin ymax zmin zmax (camera fit); default: data bounds")
    ap.add_argument("--parallel-scale", type=float, default=None)
    ap.add_argument("--radius-scale", type=float, default=1.0)
    ap.add_argument("--no-walls", action="store_true")
    ap.add_argument("--light-dir", type=float, nargs=3, default=[0.35, -0.5, 0.8])
    ap.add_argument("--paper-color", type=float, nargs=3, default=[0.95, 0.62, 0.20])
    ap.add_argument("--stone-color", type=float, nargs=3, default=[0.15, 0.21, 0.38])
    ap.add_argument("--wall-color", type=float, nargs=3, default=[0.62, 0.66, 0.72])
    ap.add_argument("--background", type=float, nargs=3, default=[1.0, 1.0, 1.0])
    ap.add_argument("--frames", type=int, default=1, help="benchmark N consecutive frames")
    ap.add_argument("--step-stride", type=int, default=40000)
    ap.add_argument("--flow", default=None,
                    help="static flow field VTK (enables velocity arrows), e.g. static-flow.vtk")
    ap.add_argument("--arrows", type=int, default=2000)
    ap.add_argument("--arrow-factor", type=float, default=0.005,
                    help="arrow length = factor * |v| (same as the PyVista render)")
    ap.add_argument("--arrow-bins", type=int, default=20, help="jet colormap bins")
    ap.add_argument("--arrow-opacity", type=float, default=0.5)
    ap.add_argument("--arrow-radius", type=float, default=0.045,
                    help="shaft radius as a fraction of arrow length")
    ap.add_argument("--arrow-clim", type=float, nargs=2, default=None)
    ap.add_argument("--no-cull", action="store_true", help="disable backface culling")
    ap.add_argument("--out-dir", default=None,
                    help="render a full sequence into this folder and encode MP4/GIF")
    ap.add_argument("--fps", type=float, default=10.0)
    ap.add_argument("--frame-stride", type=int, default=1)
    ap.add_argument("--gif-width", type=int, default=1280)
    ap.add_argument("--no-mp4", action="store_true")
    ap.add_argument("--no-gif", action="store_true")
    args = ap.parse_args(argv)

    case = Path(args.case).resolve()
    fi = args.frame_index
    if args.out_dir and args.step is None and fi is None:
        fi = 0                      # fit the camera on the first frame of the sequence
    step, ppath = pick_frame(case, args.particles, args.step, fi)

    t0 = time.time()
    A = Anari(find_paraview_bin(args.paraview_bin))
    print(f"[anari] device ready in {time.time() - t0:.1f}s  (visrtx)")

    pts, rad, typ = read_particles(ppath)
    print(f"[data] step={step}  {len(pts):,} particles  {ppath.name}")

    view_d, view_up = view_basis(args.view)
    surfaces = []
    part_geoms = []

    for tval, rgb in ((0.0, args.paper_color), (1.0, args.stone_color)):
        m = typ == tval
        if not m.any():
            continue
        a_pos = A.array1d(pts[m], AT["FLOAT32_VEC3"])
        a_rad = A.array1d(rad[m] * args.radius_scale, AT["FLOAT32"])
        geom = A.lib.anariNewGeometry(A.device, b"sphere")
        A.set_obj(geom, "vertex.position", AT["ARRAY1D"], a_pos)
        A.set_obj(geom, "vertex.radius", AT["ARRAY1D"], a_rad)
        A.commit(geom)

        mat = A.lib.anariNewMaterial(A.device, b"matte")
        A.set(mat, "color", AT["FLOAT32_VEC3"], np.array(rgb, np.float32))
        A.commit(mat)

        surf = A.lib.anariNewSurface(A.device)
        A.set_obj(surf, "geometry", AT["GEOMETRY"], geom)
        A.set_obj(surf, "material", AT["MATERIAL"], mat)
        A.commit(surf)
        surfaces.append(surf)
        part_geoms.append((geom, tval))

    # ---- velocity arrows from the static flow field ----
    arrow_clim = None
    if args.flow:
        flow_path = Path(args.flow)
        if not flow_path.is_absolute():
            flow_path = case / flow_path
        if not flow_path.exists():
            for cand in ("static-flow.vtk", "static-flow-14.vtk"):
                if (case / cand).exists():
                    flow_path = case / cand
                    break
        if not flow_path.exists():
            raise SystemExit(f"flow field not found: {args.flow}")

        fpts, fvec = read_flow_field(flow_path)
        fspeed = np.linalg.norm(fvec, axis=1)
        sel = sample_flow(fpts, args.arrows)
        p, v, s = fpts[sel], fvec[sel], fspeed[sel]
        L = s * args.arrow_factor
        d = v / np.maximum(s, 1e-9)[:, None]
        p0 = p
        p1 = p + d * (0.70 * L)[:, None]
        p2 = p + d * L[:, None]
        r_shaft = args.arrow_radius * L
        r_head = 0.14 * L
        clim = args.arrow_clim or (0.0, float(np.percentile(fspeed, 99.5)))
        arrow_clim = clim
        t = np.clip((s - clim[0]) / max(clim[1] - clim[0], 1e-9), 0, 1)
        bidx = np.minimum((t * args.arrow_bins).astype(int), args.arrow_bins - 1)

        for b in range(args.arrow_bins):
            m = bidx == b
            if not m.any():
                continue
            rgb = jet_rgb((b + 0.5) / args.arrow_bins).astype(np.float32)

            pos = np.empty((2 * m.sum(), 3), np.float32)
            pos[0::2] = p0[m]
            pos[1::2] = p1[m]
            shaft = A.lib.anariNewGeometry(A.device, b"cylinder")
            A.set_obj(shaft, "vertex.position", AT["ARRAY1D"],
                      A.array1d(pos, AT["FLOAT32_VEC3"]))
            A.set_obj(shaft, "primitive.radius", AT["ARRAY1D"],
                      A.array1d(r_shaft[m], AT["FLOAT32"]))
            A.commit(shaft)

            cpos = np.empty((2 * m.sum(), 3), np.float32)
            cpos[0::2] = p2[m]
            cpos[1::2] = p1[m]
            crad = np.empty(2 * m.sum(), np.float32)
            crad[0::2] = 0.0
            crad[1::2] = r_head[m]
            head = A.lib.anariNewGeometry(A.device, b"cone")
            A.set_obj(head, "vertex.position", AT["ARRAY1D"],
                      A.array1d(cpos, AT["FLOAT32_VEC3"]))
            A.set_obj(head, "vertex.radius", AT["ARRAY1D"],
                      A.array1d(crad, AT["FLOAT32"]))
            A.commit(head)

            # emissive PBR: arrows keep their colormap colour regardless of lighting
            amat = A.lib.anariNewMaterial(A.device, b"physicallyBased")
            A.set(amat, "baseColor", AT["FLOAT32_VEC3"], np.zeros(3, np.float32))
            A.set(amat, "emissive", AT["FLOAT32_VEC3"], rgb)
            A.set(amat, "roughness", AT["FLOAT32"], C.c_float(1.0))
            A.set(amat, "metallic", AT["FLOAT32"], C.c_float(0.0))
            A.set(amat, "opacity", AT["FLOAT32"], C.c_float(args.arrow_opacity))
            A.set_string(amat, "alphaMode", "blend")
            A.commit(amat)
            for gg in (shaft, head):
                asurf = A.lib.anariNewSurface(A.device)
                A.set_obj(asurf, "geometry", AT["GEOMETRY"], gg)
                A.set_obj(asurf, "material", AT["MATERIAL"], amat)
                A.commit(asurf)
                surfaces.append(asurf)
        print(f"[data] arrows {len(sel)} ({args.arrow_bins} bins, "
              f"|v| {s.min():.1f}-{s.max():.1f} m/s) from {flow_path.name}")

    wall_path = None
    wall_geom = None
    wall_arrays = None
    if not args.no_walls and args.walls:
        cand = case / args.walls.replace("*", str(step))
        if cand.exists():
            wall_path = cand
    if wall_path is not None:
        wpts, faces = read_stl_triangles(wall_path, view_d)
        a_wp = A.array1d(wpts, AT["FLOAT32_VEC3"])
        a_wi = A.array1d(faces, AT["UINT32_VEC3"])
        wg = A.lib.anariNewGeometry(A.device, b"triangle")
        A.set_obj(wg, "vertex.position", AT["ARRAY1D"], a_wp)
        A.set_obj(wg, "primitive.index", AT["ARRAY1D"], a_wi)   # NOT "index"
        A.commit(wg)
        wmat = A.lib.anariNewMaterial(A.device, b"matte")
        A.set(wmat, "color", AT["FLOAT32_VEC3"], np.array(args.wall_color, np.float32))
        A.commit(wmat)
        wsurf = A.lib.anariNewSurface(A.device)
        A.set_obj(wsurf, "geometry", AT["GEOMETRY"], wg)
        A.set_obj(wsurf, "material", AT["MATERIAL"], wmat)
        A.commit(wsurf)
        surfaces.append(wsurf)
        wall_geom = wg
        wall_arrays = (a_wp, a_wi)
        print(f"[data] walls {len(faces):,} triangles  {wall_path.name}")

    world = A.lib.anariNewWorld(A.device)
    A.set_obj(world, "surface", AT["ARRAY1D"],
              A.array1d(np.array(surfaces, np.uint64), AT["SURFACE"]))

    def make_light(direction, power):
        lt = A.lib.anariNewLight(A.device, b"directional")
        A.set(lt, "direction", AT["FLOAT32_VEC3"], np.asarray(direction, np.float32))
        A.set(lt, "color", AT["FLOAT32_VEC3"], np.array([1.0, 1.0, 1.0], np.float32))
        A.set(lt, "irradiance", AT["FLOAT32_VEC3"], np.array([power] * 3, np.float32))
        A.set(lt, "angularDiameter", AT["FLOAT32"], C.c_float(0.0))
        A.commit(lt)
        return lt

    lights = [make_light(args.light_dir, 1.8),
              make_light([-0.75, 0.35, 0.55], 0.7),
              make_light([0.55, -0.7, 0.45], 0.45)]
    A.set_obj(world, "light", AT["ARRAY1D"],
              A.array1d(np.array(lights, np.uint64), AT["LIGHT"]))
    A.commit(world)

    # camera fit
    if args.box is not None:
        bounds = list(args.box)
    else:
        b = [float(v) for v in (pts.min(0).tolist() + pts.max(0).tolist())]
        bounds = [b[0], b[3], b[1], b[4], b[2], b[5]]
    if args.box is None and wall_path is not None:
        # include wall extent without a second pyvista read
        import pyvista as pv
        m = pv.read(str(wall_path))
        bounds = [min(bounds[0], m.bounds[0]), max(bounds[1], m.bounds[1]),
                  min(bounds[2], m.bounds[2]), max(bounds[3], m.bounds[3]),
                  min(bounds[4], m.bounds[4]), max(bounds[5], m.bounds[5])]
    pos, center, upn, scale = camera_from_bounds(bounds, args.view,
                                                 args.res[0] / args.res[1])
    if args.parallel_scale:
        scale = args.parallel_scale

    cam = A.lib.anariNewCamera(A.device, b"orthographic")
    A.set(cam, "position", AT["FLOAT32_VEC3"], pos.astype(np.float32))
    A.set(cam, "direction", AT["FLOAT32_VEC3"], view_d)
    A.set(cam, "up", AT["FLOAT32_VEC3"], upn.astype(np.float32))
    A.set(cam, "height", AT["FLOAT32"], C.c_float(2.0 * scale))
    A.set(cam, "aspect", AT["FLOAT32"], C.c_float(args.res[0] / args.res[1]))
    A.commit(cam)

    renderer = A.lib.anariNewRenderer(A.device, args.renderer.encode())
    A.set(renderer, "pixelSamples", AT["UINT32"], C.c_uint(args.samples))
    A.set(renderer, "background", AT["FLOAT32_VEC4"],
          np.array([*args.background, 1.0], np.float32))
    A.set(renderer, "denoise", AT["BOOL"], C.c_bool(not args.no_denoise))
    A.set(renderer, "cullTriangleBackfaces", AT["BOOL"], C.c_bool(not args.no_cull))
    A.set_string(renderer, "tonemap", args.tonemap)
    A.commit(renderer)

    rw, rh = args.res[0] * args.ssaa, args.res[1] * args.ssaa
    frame = A.lib.anariNewFrame(A.device)
    A.set(frame, "size", AT["UINT32_VEC2"], np.array([rw, rh], np.uint32))
    A.set(frame, "channel.color", AT["DATA_TYPE"], C.c_int(AT["UFIXED8_RGBA_SRGB"]))
    A.set_obj(frame, "renderer", AT["RENDERER"], renderer)
    A.set_obj(frame, "camera", AT["CAMERA"], cam)
    A.set_obj(frame, "world", AT["WORLD"], world)
    A.commit(frame)

    def render_once():
        A.lib.anariRenderFrame(A.device, frame)
        while not A.lib.anariFrameReady(A.device, frame, 0):
            time.sleep(0.001)

    t0 = time.time()
    render_once()
    t_first = time.time() - t0
    t0 = time.time()
    render_once()
    t_second = time.time() - t0
    print(f"[time] first {t_first:.2f}s  second {t_second:.2f}s")

    if args.out_dir:
        out_dir = Path(args.out_dir)
        frames_dir = out_dir / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)
        for old in frames_dir.glob("frame_*.png"):
            old.unlink()
        all_frames = list_frames(case, args.particles)[::max(1, args.frame_stride)]
        print(f"[seq] {len(all_frames)} frames @ {args.fps:g} fps -> {frames_dir}")
        cur = {}
        t_all = time.time()
        for i, (st, p) in enumerate(all_frames):
            t0 = time.time()
            p2, r2, t2v = read_particles(p)
            for geom, tval in part_geoms:
                mm = t2v == tval
                a_p = A.array1d(p2[mm], AT["FLOAT32_VEC3"])
                a_r = A.array1d(r2[mm] * args.radius_scale, AT["FLOAT32"])
                A.set_obj(geom, "vertex.position", AT["ARRAY1D"], a_p)
                A.set_obj(geom, "vertex.radius", AT["ARRAY1D"], a_r)
                A.commit(geom)
                cur[geom] = (a_p, a_r)
            if wall_geom is not None:
                wp = case / args.walls.replace("*", str(st))
                if wp.exists():
                    wpts, faces = read_stl_triangles(wp, view_d)
                    a_wp = A.array1d(wpts, AT["FLOAT32_VEC3"])
                    a_wi = A.array1d(faces, AT["UINT32_VEC3"])
                    A.set_obj(wall_geom, "vertex.position", AT["ARRAY1D"], a_wp)
                    A.set_obj(wall_geom, "primitive.index", AT["ARRAY1D"], a_wi)
                    A.commit(wall_geom)
                    cur["wall"] = (a_wp, a_wi)
            render_once()
            save_frame(A, frame, frames_dir / f"frame_{i:05d}.png", args.res, args.ssaa,
                       arrow_clim)
            print(f"  [{i + 1}/{len(all_frames)}] step={st}  {time.time() - t0:.2f}s",
                  flush=True)
        pattern = "frame_%05d.png"
        if not args.no_mp4:
            mp4 = out_dir / "animation.mp4"
            encode_mp4(frames_dir, pattern, mp4, args.fps)
            print(f"[encode] {mp4}")
        if not args.no_gif:
            gif = out_dir / "animation.gif"
            encode_gif(frames_dir, pattern, gif, args.fps, args.gif_width)
            print(f"[encode] {gif}")
        print(f"[done] {time.time() - t_all:.0f}s")
        return

    if args.frames > 1:
        print(f"[bench] {args.frames} frames @ {args.res[0]}x{args.res[1]}, "
              f"{args.samples} spp, ssaa {args.ssaa}")
        times = []
        for k in range(args.frames):
            st = step + k * args.step_stride
            p2, r2, t2v = read_particles(case / args.particles.replace("*", str(st)))
            t0 = time.time()
            for geom, tval in part_geoms:
                mm = t2v == tval
                A.set_obj(geom, "vertex.position", AT["ARRAY1D"],
                          A.array1d(p2[mm], AT["FLOAT32_VEC3"]))
                A.set_obj(geom, "vertex.radius", AT["ARRAY1D"],
                          A.array1d(r2[mm] * args.radius_scale, AT["FLOAT32"]))
                A.commit(geom)
            render_once()
            times.append(time.time() - t0)
            print(f"  frame {k + 1}/{args.frames} step={st}: {times[-1]:.3f}s")
        print(f"[bench] mean {np.mean(times[1:]):.3f}s/frame")

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    save_frame(A, frame, Path(args.out), args.res, args.ssaa, arrow_clim)
    print(f"[out] {args.out}")
    for sev, msg in A.logs[-4:]:
        print(f"[log {sev}] {msg[:140]}")


if __name__ == "__main__":
    main()
