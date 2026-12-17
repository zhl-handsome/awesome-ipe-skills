"""Camera presets and animation plans.

The camera is a pure function of animation ``progress`` in [0, 1]; the render
loop calls ``plan.state(progress, mesh)`` once per frame and applies the result.
Modes: fixed, orbit, pan, dolly, follow, keyframes (+ presets scientific,
turntable, scientific_intro, cinematic).  Default convention (view="+x"):
camera at +x looking -x, +z up, +y to the right, +x out of the screen.
"""

import copy
from dataclasses import dataclass
from typing import List, Optional

import numpy as np

VIEW_DIRS = {
    "+x": np.array([1.0, 0.0, 0.0]),
    "-x": np.array([-1.0, 0.0, 0.0]),
    "+y": np.array([0.0, 1.0, 0.0]),
    "-y": np.array([0.0, -1.0, 0.0]),
    "+z": np.array([0.0, 0.0, 1.0]),
    "-z": np.array([0.0, 0.0, -1.0]),
    "isometric": np.array([1.0, 1.0, 1.0]) / np.sqrt(3.0),
}
VIEW_UPS = {
    "+x": np.array([0.0, 0.0, 1.0]),
    "-x": np.array([0.0, 0.0, 1.0]),
    "+y": np.array([0.0, 0.0, 1.0]),
    "-y": np.array([0.0, 0.0, 1.0]),
    "+z": np.array([0.0, 1.0, 0.0]),
    "-z": np.array([0.0, 1.0, 0.0]),
    "isometric": np.array([0.0, 0.0, 1.0]),
}
AXIS_BASIS = {
    "z": (np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])),
    "x": (np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 1.0])),
    "y": (np.array([1.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0])),
}


def ease(t, mode):
    """Easing function t in [0,1] -> [0,1]."""
    t = float(np.clip(t, 0.0, 1.0))
    if mode in ("linear", None):
        return t
    if mode in ("smoothstep", "ease_in_out"):
        return t * t * (3.0 - 2.0 * t)
    if mode == "smootherstep":
        return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)
    if mode == "ease_in":
        return t * t
    if mode == "ease_out":
        return 1.0 - (1.0 - t) * (1.0 - t)
    return t


def catmull_rom(progs, values, t):
    """Catmull-Rom spline through control points ``values`` at progress ``progs``."""
    n = len(progs)
    if n == 1:
        return values[0].copy()
    st = progs[0] + (progs[-1] - progs[0]) * float(np.clip(t, 0.0, 1.0))
    i = int(np.clip(np.searchsorted(progs, st, side="right") - 1, 0, n - 2))
    p0 = values[max(i - 1, 0)]
    p1 = values[i]
    p2 = values[i + 1]
    p3 = values[min(i + 2, n - 1)]
    denom = progs[i + 1] - progs[i]
    u = 0.0 if denom == 0 else (st - progs[i]) / denom
    u2, u3 = u * u, u * u * u
    return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2
                  + (-p0 + 3 * p1 - 3 * p2 + p3) * u3)


def interp_values(progs, values, t, mode):
    """Interpolate (n, d) ``values`` at ``t`` across control points ``progs``."""
    n = len(progs)
    if n == 1:
        return values[0].copy()
    if mode == "catmull_rom":
        return catmull_rom(progs, values, t)
    t = float(np.clip(t, 0.0, 1.0))
    i = int(np.clip(np.searchsorted(progs, t, side="right") - 1, 0, n - 2))
    denom = progs[i + 1] - progs[i]
    u = 0.0 if denom == 0 else (t - progs[i]) / denom
    u = ease(u, mode)
    return values[i] * (1.0 - u) + values[i + 1] * u


def slerp(a, b, t):
    a, b = np.asarray(a, float), np.asarray(b, float)
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na < 1e-12 or nb < 1e-12:
        return np.array([0.0, 0.0, 1.0])
    a, b = a / na, b / nb
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    theta = np.arccos(d)
    if np.sin(theta) < 1e-8:
        return a
    return (np.sin((1 - t) * theta) * a + np.sin(t * theta) * b) / np.sin(theta)


@dataclass
class CameraState:
    position: np.ndarray
    focal_point: np.ndarray
    view_up: np.ndarray
    projection: str = "parallel"
    parallel_scale: Optional[float] = None


def apply_state(plotter, state: CameraState):
    cam = plotter.camera
    cam.parallel_projection = (state.projection == "parallel")
    cam.position = tuple(float(x) for x in state.position)
    cam.focal_point = tuple(float(x) for x in state.focal_point)
    cam.up = tuple(float(x) for x in state.view_up)
    if state.parallel_scale is not None:
        cam.parallel_scale = float(state.parallel_scale)


class CameraPlan:
    def __init__(self, cfg, bounds):
        self.cfg = copy.deepcopy(cfg)
        self._resolve_preset()
        b = np.asarray(bounds, float)
        self.center = np.array([(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2])
        ext = np.array([b[1] - b[0], b[3] - b[2], b[5] - b[4]])
        self.extent = float(ext.max()) if ext.max() > 1e-12 else 1.0
        self.fit_scale = self.extent * 0.6   # ~20% margin so the model is not clipped
        self.dist = self.extent * 2.0

    # ---- preset -> concrete mode/params ------------------------------------
    def _resolve_preset(self):
        from .config import Keyframe
        c = self.cfg
        p = c.preset
        if p == "scientific":
            c.mode, c.view = "fixed", "+x"
        elif p == "turntable":
            c.mode, c.axis, c.angle_start, c.angle_end = "orbit", "z", 0.0, 360.0
            c.interpolation = "smoothstep"
        elif p == "cinematic":
            c.mode, c.axis, c.angle_start, c.angle_end = "orbit", "z", -20.0, 20.0
            c.interpolation = "smootherstep"
        elif p == "scientific_intro":
            c.mode = "keyframes"
            c.interpolation = "smoothstep"
            # resolved lazily in _keyframes (needs center/dist)
            self._intro = True
        c.preset = None

    def _view_dir(self):
        return VIEW_DIRS.get(self.cfg.view, VIEW_DIRS["+x"])

    def _view_up(self):
        return VIEW_UPS.get(self.cfg.view, VIEW_UPS["+x"])

    def _ps(self):
        c = self.cfg
        return c.parallel_scale if c.parallel_scale is not None else self.fit_scale / c.zoom

    def _view_dist(self):
        # perspective: zoom = move closer/farther; parallel: distance is cosmetic
        if self.cfg.projection == "perspective":
            return self.dist / max(self.cfg.zoom, 1e-6)
        return self.dist

    # ---- individual modes ---------------------------------------------------
    def _fixed_state(self):
        c = self.cfg
        pos = np.asarray(c.position, float) if c.position else self.center + self._view_dir() * self._view_dist()
        focal = np.asarray(c.focal_point, float) if c.focal_point else self.center
        up = np.asarray(c.view_up, float) if c.view_up else self._view_up()
        return CameraState(pos, focal, up, c.projection, float(self._ps()))

    def _orbit_state(self, t):
        c = self.cfg
        u, v = AXIS_BASIS.get(c.axis, AXIS_BASIS["z"])
        ang = np.deg2rad(c.angle_start + (c.angle_end - c.angle_start) * ease(t, c.interpolation))
        pos = self.center + self.dist * c.radius_scale * (np.cos(ang) * u + np.sin(ang) * v)
        up = np.asarray(c.view_up, float) if c.view_up else np.array([0.0, 0.0, 1.0])
        return CameraState(pos, self.center, up, c.projection, float(self._ps()))

    def _pan_state(self, t):
        c = self.cfg
        start = np.asarray(c.start_focal_point, float) if c.start_focal_point else self.center
        end = np.asarray(c.end_focal_point, float) if c.end_focal_point else self.center
        focal = start + (end - start) * ease(t, c.interpolation)
        pos = focal + self._view_dir() * self.dist
        up = np.asarray(c.view_up, float) if c.view_up else self._view_up()
        return CameraState(pos, focal, up, c.projection, float(self._ps()))

    def _dolly_state(self, t):
        c = self.cfg
        s0 = c.start_scale if c.start_scale is not None else 1.4
        s1 = c.end_scale if c.end_scale is not None else 0.6
        s = s0 + (s1 - s0) * ease(t, c.interpolation)
        return CameraState(self.center + self._view_dir() * self.dist, self.center,
                           self._view_up(), c.projection, self.fit_scale * s)

    def _follow_state(self, t, mesh):
        c = self.cfg
        if mesh is None:
            return self._fixed_state()
        f = c.follow
        pts = np.asarray(mesh.points)
        if f.type == "particle_id":
            if f.id is None:
                raise ValueError("follow.type=particle_id requires follow.id")
            ids = mesh.point_data.get("id")
            if ids is None:
                raise ValueError("follow.type=particle_id but no 'id' array present")
            m = np.asarray(ids) == f.id
            focal = pts[m].mean(axis=0) if m.any() else self.center
        elif f.type == "particle_type_centroid":
            typ = mesh.point_data.get("type")
            if typ is None:
                raise ValueError("follow.type=particle_type_centroid but no 'type' array")
            m = np.asarray(typ) == f.type_id
            focal = pts[m].mean(axis=0) if m.any() else self.center
        else:  # particle_centroid
            focal = pts.mean(axis=0)
        up = np.asarray(c.view_up, float) if c.view_up else np.array([0.0, 0.0, 1.0])
        return CameraState(focal + np.asarray(f.offset, float), focal, up,
                           c.projection, float(self._ps()))

    def _keyframe_state(self, t):
        from .config import Keyframe
        c = self.cfg
        if getattr(self, "_intro", False):
            iso, xd = VIEW_DIRS["isometric"], VIEW_DIRS["+x"]
            kf = [
                Keyframe(0.0, position=self.center + iso * self.dist, focal_point=self.center, view_up=[0, 0, 1]),
                Keyframe(0.18, position=self.center + iso * self.dist * 0.9, focal_point=self.center, view_up=[0, 0, 1]),
                Keyframe(0.40, position=self.center + xd * self.dist, focal_point=self.center, view_up=[0, 0, 1]),
                Keyframe(1.0, position=self.center + xd * self.dist, focal_point=self.center, view_up=[0, 0, 1]),
            ]
        else:
            kf = c.keyframes
        if not kf:
            return self._fixed_state()
        kf = sorted(kf, key=lambda k: k.progress)
        progs = np.array([k.progress for k in kf], float)

        def arr(k, name, default):
            v = getattr(k, name)
            return np.asarray(v, float) if v is not None else default

        positions = np.array([arr(k, "position", self.center + self._view_dir() * self.dist) for k in kf])
        focals = np.array([arr(k, "focal_point", self.center) for k in kf])
        ups = [np.asarray(k.view_up, float) if k.view_up else np.array([0.0, 0.0, 1.0]) for k in kf]
        scales = np.array([k.parallel_scale if k.parallel_scale is not None
                           else self.fit_scale / (k.zoom or c.zoom or 1.0) for k in kf])[:, None]

        interp = c.interpolation
        pos = interp_values(progs, positions, t, interp)
        focal = interp_values(progs, focals, t, interp)
        ps = float(interp_values(progs, scales, t, interp)[0])
        if c.allow_roll and len(kf) > 1:
            up = self._slerp_path(progs, ups, t)
        else:
            up = np.array([0.0, 0.0, 1.0])
        return CameraState(pos, focal, up, c.projection, ps)

    @staticmethod
    def _slerp_path(progs, ups, t):
        n = len(progs)
        if n == 1:
            return ups[0]
        t = float(np.clip(t, 0.0, 1.0))
        i = int(np.clip(np.searchsorted(progs, t, side="right") - 1, 0, n - 2))
        denom = progs[i + 1] - progs[i]
        u = 0.0 if denom == 0 else (t - progs[i]) / denom
        return slerp(ups[i], ups[i + 1], u)

    # ---- dispatch -----------------------------------------------------------
    def state(self, progress, mesh=None):
        m = self.cfg.mode
        if m == "orbit":
            return self._orbit_state(progress)
        if m == "pan":
            return self._pan_state(progress)
        if m in ("dolly", "zoom"):
            return self._dolly_state(progress)
        if m == "follow":
            return self._follow_state(progress, mesh)
        if m == "keyframes":
            return self._keyframe_state(progress)
        return self._fixed_state()
