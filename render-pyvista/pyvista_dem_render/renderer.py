"""Renderer: build actors once, then stream frames with a fixed camera & clim.

Particles are rendered with ``vtkPointGaussianMapper`` (via PyVista) using the
``radius`` array as the per-point scale, so particle diameter = 2*radius*scale
in world coordinates.  A sphere-glyph mode is available as a slower, higher-
quality fallback.  The particle actor is reused across frames (only its input
dataset is re-pointed) so nothing is re-created per frame except dynamic walls.
"""

import os

import numpy as np
import pyvista as pv

from .camera import apply_state
from .io import SCALAR_NAME, WALL_EXTS, load_mesh, parse_frames, discover_files
from .io import compute_scalar_values


# Particle look (matches the user's c03_* reference scripts): default gaussian
# splat (soft, ParaView Point Gaussian style) + render_points_as_spheres,
# NOT a custom hard-disk shader.  Walls are unlit translucent gray so the
# tumbling charge reads clearly through the shell.


class WallManager:
    """Resolves which wall meshes are visible at each particle timestep."""

    def __init__(self, wall_configs):
        self.static = []    # [(mesh, cfg), ...]
        self.series = []    # [{"cfg": cfg, "frames": {ts: mesh}, "timesteps": [...]}, ...]
        for wc in wall_configs:
            paths = discover_files(wc.pattern, WALL_EXTS)
            if not paths:
                print(f"[warn] no wall files match: {wc.pattern}")
                continue
            frames = parse_frames(paths, warn=False)
            if wc.dynamic and frames:
                d = {ts: load_mesh(p) for ts, p in frames}
                self.series.append({"cfg": wc, "frames": d, "timesteps": sorted(d)})
            else:
                for p in paths:
                    self.static.append((load_mesh(p), wc))

    def resolve(self, ts):
        """Dynamic walls visible at timestep ``ts`` -> [(mesh, cfg), ...]."""
        out = []
        for s in self.series:
            m = self._pick(s, ts)
            if m is not None:
                out.append((m, s["cfg"]))
        return out

    @staticmethod
    def _pick(series, ts):
        cfg, tss = series["cfg"], series["timesteps"]
        if ts in series["frames"]:
            return series["frames"][ts]
        idx = np.searchsorted(tss, ts)
        if cfg.sync == "exact":
            return None
        if cfg.sync == "hold_last":
            return series["frames"][tss[max(idx - 1, 0)]]
        if idx == 0:
            return series["frames"][tss[0]]
        if idx >= len(tss):
            return series["frames"][tss[-1]]
        left, right = tss[idx - 1], tss[idx]
        return series["frames"][left if (ts - left) <= (right - ts) else right]


class AnimationRenderer:
    def __init__(self, cfg, meta, walls):
        self.cfg = cfg
        self.meta = meta
        self.walls = walls
        self.plotter = None
        self._particle_actor = None
        self._sphere = None
        self._dyn_wall_actors = []
        self._time_actor = None
        self._transparent = cfg.render.background == "transparent"

    # ---- setup --------------------------------------------------------------
    def build(self):
        cfg = self.cfg
        bg = "white" if cfg.render.background == "transparent" else cfg.render.background
        self.plotter = pv.Plotter(off_screen=cfg.output.off_screen, window_size=cfg.render.resolution)
        self.plotter.set_background(bg)
        self._add_first_particles()
        for mesh, wc in self.walls.static:
            self.plotter.add_mesh(mesh, color=wc.color, opacity=wc.opacity,
                                  lighting=False,
                                  show_edges=wc.show_edges, edge_color=wc.edge_color,
                                  line_width=wc.line_width)
        if cfg.render.show_scalar_bar:
            self.plotter.add_scalar_bar(title=self._title(), n_labels=5, color="black",
                                        vertical=True, position_x=0.86, position_y=0.12,
                                        width=0.06, height=0.5)
        if cfg.render.show_axes:
            self.plotter.add_axes()
        return self

    def close(self):
        if self.plotter is not None:
            self.plotter.close()
            self.plotter = None

    def _title(self):
        u = self.cfg.scalar.unit
        return self.meta.scalar_label + (f" ({u})" if u else "")

    # ---- particles ----------------------------------------------------------
    def _prepare_mesh(self, path):
        cfg = self.cfg
        mesh = load_mesh(path, cfg.particles.stride)
        if cfg.render.clip_bounds:
            mesh = mesh.clip_box(list(cfg.render.clip_bounds), invert=False)
        rn = self._ensure_radius(mesh)
        vals, _ = compute_scalar_values(mesh, self.meta.scalar_array,
                                        cfg.scalar.mode, cfg.scalar.component)
        mesh.point_data[SCALAR_NAME] = vals
        return mesh, rn

    def _ensure_radius(self, mesh):
        src = self.meta.radius_source
        if src is None:
            raise ValueError(
                f"No radius array found. Available point arrays: {list(mesh.point_data.keys())}. "
                "Set particles.radius_array / --radius-array, or particles.constant_radius.")
        if src[0] == "array":
            return src[1]
        if src[0] == "diameter":
            mesh.point_data["radius"] = np.asarray(mesh.point_data[src[1]], float) / 2.0
            return "radius"
        mesh.point_data["radius"] = np.full(mesh.n_points, float(src[1]), float)
        return "radius"

    def _add_particle_actor(self, mesh, rn):
        cfg = self.cfg
        if cfg.particles.render_mode == "gaussian":
            a = self.plotter.add_mesh(mesh, style="points_gaussian", scalars=SCALAR_NAME,
                                      cmap=cfg.scalar.cmap, clim=self.meta.clim,
                                      emissive=False, render_points_as_spheres=True,
                                      show_scalar_bar=False, name="particles")
            a.mapper.scale_array = rn
            a.mapper.scale_factor = cfg.particles.radius_scale
            self._particle_actor = a
        else:
            if self._sphere is None:
                self._sphere = pv.Sphere(theta_resolution=cfg.particles.sphere_theta_resolution,
                                         phi_resolution=cfg.particles.sphere_phi_resolution)
            g = mesh.glyph(orient=False, scale=rn, factor=cfg.particles.radius_scale, geom=self._sphere)
            self._particle_actor = self.plotter.add_mesh(g, scalars=SCALAR_NAME, cmap=cfg.scalar.cmap,
                                                         clim=self.meta.clim, show_scalar_bar=False,
                                                         name="particles")

    def _add_first_particles(self):
        mesh, rn = self._prepare_mesh(self.meta.frames[0][1])
        self._add_particle_actor(mesh, rn)

    def _update_particles(self, mesh, rn):
        # Re-pointing mapper.dataset does NOT re-resolve the gaussian splat
        # colors (the mapper caches its scalar arrays through the active-scalars
        # pipeline; set_scalars can't fix it either), so rebuild the actor each
        # frame and let PyVista re-bake the colors. clim/cmap stay fixed.
        self.plotter.remove_actor("particles")
        self._add_particle_actor(mesh, rn)

    # ---- walls / time -------------------------------------------------------
    def _update_walls(self, ts):
        for a in self._dyn_wall_actors:
            self.plotter.remove_actor(a)
        self._dyn_wall_actors = []
        for mesh, wc in self.walls.resolve(ts):
            a = self.plotter.add_mesh(mesh, color=wc.color, opacity=wc.opacity,
                                      lighting=False,
                                      show_edges=wc.show_edges, edge_color=wc.edge_color,
                                      line_width=wc.line_width)
            self._dyn_wall_actors.append(a)

    def _update_time(self, ts):
        cfg = self.cfg
        if not cfg.render.show_time:
            return
        if cfg.render.dt is not None:
            txt = f"t = {ts * cfg.render.dt * cfg.render.time_scale:.4g} s"
        else:
            txt = f"Frame {ts}"
        if self._time_actor is not None:
            self.plotter.remove_actor(self._time_actor)
        self._time_actor = self.plotter.add_text(txt, position="upper_left", font_size=12, color="black")

    # ---- frame loop ---------------------------------------------------------
    def run_pass(self, plan, frames_dir):
        """Render one camera pass to PNG frames; return the ffmpeg glob pattern."""
        pl = self.plotter
        n = self.meta.n_frames
        pad = max(4, len(str(n)))
        for i in range(n):
            ts, path = self.meta.frames[i]
            mesh, rn = self._prepare_mesh(path)
            self._update_particles(mesh, rn)
            self._update_walls(ts)
            self._update_time(ts)
            apply_state(pl, plan.state(i / max(n - 1, 1), mesh))
            pl.screenshot(os.path.join(frames_dir, f"frame_{i:0{pad}d}.png"),
                          transparent_background=self._transparent)
        return f"frame_%0{pad}d.png"
