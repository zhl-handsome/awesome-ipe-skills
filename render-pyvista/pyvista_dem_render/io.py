"""File discovery, timestep parsing, mesh loading, array detection, inspector."""

import glob
import os
import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np
import pyvista as pv

PARTICLE_EXTS = (".vtk", ".vtp", ".vtu", ".pvtu", ".pvtp")
WALL_EXTS = (".vtk", ".vtp", ".vtu", ".stl", ".obj")

RADIUS_CANDIDATES = ["radius", "Radius", "RADIUS", "r", "particle_radius",
                     "ParticleRadius", "particleRadius"]
DIAMETER_CANDIDATES = ["diameter", "Diameter", "particle_diameter", "ParticleDiameter"]
VELOCITY_CANDIDATES = ["velocity", "Velocity", "vel", "Vel", "U",
                       "particle_velocity", "particleVelocity"]

SCALAR_NAME = "__scalar__"   # name of the computed color array placed on the mesh


def extract_timestep(stem: str, regex: Optional[str] = None) -> Optional[int]:
    """Return the numeric timestep encoded in a filename stem, or None.

    With ``regex`` the pattern must expose the step either as a named group
    ``(?P<ts>...)`` or as group 1.  Otherwise the last integer run in the stem
    is used (e.g. ``particle_000100`` -> 100).
    """
    if regex:
        m = re.search(regex, stem)
        if m:
            g = m.groupdict().get("ts") or (m.group(1) if m.groups() else None)
            if g is not None:
                return int(g)
        return None
    digits = re.findall(r"\d+", stem)
    return int(digits[-1]) if digits else None


def discover_files(source: str, extensions: Tuple[str, ...]) -> List[str]:
    """Resolve a directory, glob, or single file into a sorted list of paths."""
    if not source:
        return []
    if os.path.isdir(source):
        patterns = [os.path.join(source, "*" + e) for e in extensions]
    else:
        patterns = [source]
    out, seen = [], set()
    for p in patterns:
        for f in sorted(glob.glob(p)):
            ap = os.path.abspath(f)
            if os.path.isfile(f) and ap not in seen:
                seen.add(ap)
                out.append(f)
    return out


def parse_frames(paths: List[str], regex: Optional[str] = None,
                 warn: bool = True) -> List[Tuple[int, str]]:
    """Return [(timestep, path), ...] sorted numerically by timestep."""
    entries, missing = [], []
    for p in paths:
        ts = extract_timestep(os.path.splitext(os.path.basename(p))[0], regex)
        if ts is None:
            missing.append(p)
        else:
            entries.append((ts, p))
    if missing and warn:
        print(f"[warn] {len(missing)} file(s) have no detectable timestep:")
        for p in missing[:10]:
            print(f"        {p}")
    entries.sort(key=lambda t: t[0])
    return entries


def load_mesh(path: str, stride: int = 1) -> pv.DataSet:
    mesh = pv.read(path)
    if stride and stride > 1:
        mesh = mesh[::stride]
    return mesh


def _find_array(mesh, candidates):
    names = list(mesh.point_data.keys())
    for c in candidates:
        if c in names:
            return c
    return None


def detect_radius(mesh):
    """Return (name, values) for the radius array, or (None, None).

    A ``diameter`` array is accepted and halved so the result is always a radius.
    """
    name = _find_array(mesh, RADIUS_CANDIDATES)
    if name:
        return name, np.asarray(mesh.point_data[name], dtype=float)
    dname = _find_array(mesh, DIAMETER_CANDIDATES)
    if dname:
        return dname, np.asarray(mesh.point_data[dname], dtype=float) / 2.0
    return None, None


def detect_velocity(mesh):
    """Return (name, values) for the velocity, or (None, None).

    Accepts an Nx3 vector array, an N scalar (already a magnitude), or three
    separate vx/vy/vz scalar arrays.
    """
    name = _find_array(mesh, VELOCITY_CANDIDATES)
    if name:
        arr = np.asarray(mesh.point_data[name])
        return name, arr
    names = list(mesh.point_data.keys())
    for vx in ("vx", "Vx", "VX"):
        for vy in ("vy", "Vy", "VY"):
            for vz in ("vz", "Vz", "VZ"):
                if vx in names and vy in names and vz in names:
                    stacked = np.column_stack([mesh.point_data[vx],
                                               mesh.point_data[vy],
                                               mesh.point_data[vz]])
                    return "velocity", stacked
    return None, None


def compute_scalar_values(mesh, array_name, mode="magnitude", component=0):
    """Return (values, label) for a scalar/vector field on ``mesh``.

    mode="magnitude" -> |v| for Nx3 vectors, mode="component" -> one column,
    otherwise the array is used directly.
    """
    names = list(mesh.point_data.keys())
    if array_name not in names:
        raise ValueError(f"scalar array '{array_name}' not found. Available: {names}")
    arr = np.asarray(mesh.point_data[array_name])
    if arr.ndim == 2 and arr.shape[1] == 3 and mode == "magnitude":
        vals = np.linalg.norm(arr, axis=1)
        label = "Speed" if array_name.lower() in [v.lower() for v in VELOCITY_CANDIDATES] \
            else f"{array_name[0].upper()}{array_name[1:]} Magnitude"
    elif arr.ndim == 2 and mode == "component":
        vals = arr[:, component]
        label = f"{array_name}[{component}]"
    else:
        vals = arr.astype(float)
        label = array_name
    return vals, label


def inspect_file(path: str) -> str:
    """Return a human-readable report of a DEM result file."""
    mesh = pv.read(path)
    lines = [
        f"File: {path}",
        f"Dataset type: {type(mesh).__name__}",
        f"Number of points: {mesh.n_points}",
        f"Number of cells: {mesh.n_cells}",
        f"Bounds: {[round(float(b), 4) for b in mesh.bounds]}",
        "Point arrays:",
    ]
    for k in mesh.point_data.keys():
        a = mesh.point_data[k]
        lines.append(f"  - {k}  shape={a.shape}  "
                     f"range=({float(np.min(a)):.4g}, {float(np.max(a)):.4g})")
    lines.append("Cell arrays:")
    for k in mesh.cell_data.keys():
        lines.append(f"  - {k}")
    rname, _ = detect_radius(mesh)
    vname, _ = detect_velocity(mesh)
    lines.append(f"Detected radius array: {rname}")
    lines.append(f"Detected velocity array: {vname}")
    lines.append(f"Detected default scalar: "
                 f"{vname[0].upper()}{vname[1:]} Magnitude" if vname else "None")
    return "\n".join(lines)


@dataclass
class ScanResult:
    """Everything determined once up front so the render loop is stable."""
    frames: List[Tuple[int, str]]          # (timestep, path)
    n_frames: int
    radius_source: Tuple                      # ("array", name) | ("diameter", name) | ("constant", value) | None
    velocity_name: Optional[str]
    scalar_array: str
    scalar_label: str
    clim: Tuple[float, float]
    bounds: Tuple[float, ...]
