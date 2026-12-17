# -*- coding: utf-8 -*-
"""
Test C — multi-series engineering curves in uniform (a)(b) panels
=================================================================
Electrode transport properties vs compaction pressure:
(a) effective electronic conductivity, (b) effective ionic conductivity.
Both panels: identical geometry/fonts/linewidths, shared x limits, ONE
shared legend (same categories in both panels), physical labels.

Demonstrates the paper-wide identity idea: each material keeps one
color/marker across all panels.
DATA IS SYNTHETIC (demo).
Run:  python multi_panel.py   (outputs to examples/output/)
"""

import os
import sys
from pathlib import Path

import numpy as np

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "templates"))

import matplotlib.pyplot as plt

from matplotlib_base import (add_panel_label, apply_cej_classic_style,
                             cej_series, mm_to_inch, save_publication,
                             style_axes, DOUBLE_COLUMN_MM)

OUT = Path(__file__).resolve().parent / "output"
OUT.mkdir(exist_ok=True)


def main():
    apply_cej_classic_style()

    pressure = np.array([0, 50, 100, 150, 200, 250])   # MPa (shared x grid)

    # fixed identity per material across ALL panels
    materials = {
        "Graphite AM": np.array([12.4, 68.1, 152.3, 268.9, 402.5, 551.2]),
        "AM + 5 wt% SE": np.array([18.7, 92.4, 201.8, 349.6, 521.0, 709.4]),
        "AM + 10 wt% SE": np.array([25.3, 118.6, 259.1, 447.2, 663.8, 900.7]),
    }
    ionic = {
        "Graphite AM": np.array([1.32, 1.18, 0.96, 0.74, 0.58, 0.46]),
        "AM + 5 wt% SE": np.array([1.25, 1.08, 0.85, 0.63, 0.47, 0.36]),
        "AM + 10 wt% SE": np.array([1.18, 0.98, 0.74, 0.52, 0.38, 0.28]),
    }

    fig, (axa, axb) = plt.subplots(
        1, 2, figsize=(mm_to_inch(DOUBLE_COLUMN_MM), mm_to_inch(82)),
        constrained_layout=True)

    handles = None
    for i, label in enumerate(materials):
        color, marker = cej_series(i)
        la, = axa.plot(pressure, materials[label], color=color, marker=marker,
                       lw=1.15, ms=4.8, markeredgewidth=0.8, label=label)
        axb.plot(pressure, ionic[label], color=color, marker=marker,
                 lw=1.15, ms=4.8, markeredgewidth=0.8)
        if handles is None:
            handles = [la]

    axa.set_xlabel("Compaction pressure (MPa)")
    axa.set_ylabel(r"Electronic conductivity (S m$^{-1}$)")
    axa.set_xlim(0, 250)
    add_panel_label(axa, "(a)")
    style_axes(axa)

    axb.set_xlabel("Compaction pressure (MPa)")
    axb.set_ylabel(r"Ionic conductivity (S m$^{-1}$)")
    axb.set_xlim(0, 250)                      # shared x limits across panels
    add_panel_label(axb, "(b)")
    style_axes(axb)

    # ONE shared legend (same categories in both panels)
    axa.legend(frameon=False, loc="upper left", fontsize=8)

    save_publication(fig, str(OUT / "test_c_multi_panel"))
    print("saved:", OUT / "test_c_multi_panel.pdf", "+ .png")


if __name__ == "__main__":
    main()
