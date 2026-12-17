"""Generate a small synthetic DEM dataset for testing pyvista-dem-render."""

import os

import numpy as np
import pyvista as pv


def make_dataset(outdir, n_frames=5, n_particles=300, seed=0):
    """Write particle VTK frames + a static box wall + a dynamic moving wall."""
    os.makedirs(outdir, exist_ok=True)
    rng = np.random.default_rng(seed)

    pv.Box(bounds=(-3, 3, -3, 3, -3, 3)).triangulate().save(
        os.path.join(outdir, "wall_box.stl"))

    pos = rng.uniform(-2.5, 2.5, size=(n_particles, 3))
    radius = rng.uniform(0.05, 0.15, size=n_particles)
    for i in range(n_frames):
        vel = rng.uniform(-1, 1, size=(n_particles, 3))
        m = pv.PolyData(pos + vel * i * 0.1)
        m["radius"] = radius
        m["velocity"] = vel
        m["id"] = np.arange(n_particles, dtype=float)
        m["type"] = np.zeros(n_particles)
        m.save(os.path.join(outdir, f"particle_{i:04d}.vtk"))

        cyl = pv.Cylinder(center=(0, 0, -2.5 + i * 0.3), direction=(0, 0, 1),
                          radius=0.3, height=5.0).triangulate()
        cyl.save(os.path.join(outdir, f"wall_moving_{i:04d}.stl"))
    return outdir


if __name__ == "__main__":
    make_dataset("synthetic")
    print("synthetic dataset written to ./synthetic")
