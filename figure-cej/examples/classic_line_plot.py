# -*- coding: utf-8 -*-
"""
Test A — classic line + marker performance curve
================================================
Single-column figure: electrode porosity vs compaction pressure for four
SE mass fractions. Demonstrates: Times serif + STIX, four-sided black box,
inward left/bottom major ticks, no minors, no grid, frameless single-column
legend with physical labels, markers on sampled points, thin lines.

DATA IS SYNTHETIC (demo) — replace with real simulation/experiment outputs.
Run:  python classic_line_plot.py   (outputs to examples/output/)
"""

import os
import sys
from pathlib import Path

import numpy as np

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "templates"))

import matplotlib.pyplot as plt

from matplotlib_base import (add_panel_label, apply_cej_classic_style,
                             cej_series, cej_size, save_publication, style_axes)

OUT = Path(__file__).resolve().parent / "output"
OUT.mkdir(exist_ok=True)


def main():
    apply_cej_classic_style()

    # synthetic demo data — 6 sampled pressures per series
    pressure = np.array([0, 50, 100, 150, 200, 250])       # MPa
    porosity = {
        "5 wt% SE":  np.array([0.452, 0.398, 0.362, 0.338, 0.321, 0.309]),
        "10 wt% SE": np.array([0.478, 0.421, 0.384, 0.359, 0.342, 0.330]),
        "15 wt% SE": np.array([0.501, 0.447, 0.408, 0.381, 0.363, 0.350]),
        "20 wt% SE": np.array([0.523, 0.469, 0.429, 0.402, 0.383, 0.370]),
    }

    fig, ax = plt.subplots(figsize=cej_size("single", aspect=1.20),
                           constrained_layout=True)

    for i, (label, y) in enumerate(porosity.items()):   # dict order = low->high SE
        color, marker = cej_series(i)
        ax.plot(pressure, y, color=color, marker=marker,
                lw=1.15, ms=4.8, markeredgewidth=0.8, label=label)

    ax.set_xlabel("Compaction pressure (MPa)")
    ax.set_ylabel("Porosity (-)")
    ax.set_xlim(0, 250)
    ax.legend(frameon=False, loc="upper right", ncol=1)
    add_panel_label(ax, "")            # single panel: no (a) needed
    style_axes(ax)

    save_publication(fig, str(OUT / "test_a_classic_line"))
    print("saved:", OUT / "test_a_classic_line.pdf", "+ .png")


if __name__ == "__main__":
    main()
