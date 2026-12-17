# -*- coding: utf-8 -*-
"""
Test B — two-panel GPU scaling benchmark (weak + strong)
========================================================
(a) Weak scaling: time per step vs number of GPUs, four particle-per-GPU
    loads, black ^ / red v / green D / blue <, labels in $5.0\\times10^{6}$
    math form.
(b) Strong scaling: speedup vs GPUs with the ideal linear line as a thin
    gray dashed reference that never outshines data.

Double-column (190 mm) figure, uniform panels, one shared legend.
DATA IS SYNTHETIC (demo).
Run:  python scaling_test.py   (outputs to examples/output/)
"""

import os
import sys
from pathlib import Path

import numpy as np

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "templates"))

import matplotlib.pyplot as plt

from matplotlib_base import (add_panel_label, apply_cej_classic_style,
                             mm_to_inch, save_publication,
                             style_axes, DOUBLE_COLUMN_MM)

OUT = Path(__file__).resolve().parent / "output"
OUT.mkdir(exist_ok=True)


def main():
    apply_cej_classic_style()

    gpus = np.array([1, 2, 4, 8, 16, 32])

    # weak scaling: time per step grows slowly with GPU count
    loads = [(5.0, np.array([1.00, 1.04, 1.09, 1.16, 1.27, 1.41])),
             (7.5, np.array([1.48, 1.53, 1.61, 1.71, 1.86, 2.06])),
             (10.0, np.array([1.95, 2.02, 2.12, 2.26, 2.46, 2.73])),
             (12.5, np.array([2.41, 2.50, 2.63, 2.81, 3.07, 3.41]))]

    # strong scaling: total particle count fixed; efficiency degrades
    t_strong = np.array([100.0, 52.6, 27.9, 15.1, 8.4, 4.9])
    speedup = t_strong[0] / t_strong

    fig, (axa, axb) = plt.subplots(
        1, 2, figsize=(mm_to_inch(DOUBLE_COLUMN_MM), mm_to_inch(82)),
        constrained_layout=True)

    # (a) weak scaling — benchmark pairing: black ^ / red v / green D / blue <
    bench_style = [("black", "^"), ("#E41A1C", "v"), ("#00A83B", "D"), ("#1747C8", "<")]
    for (n_million, y), (color, marker) in zip(loads, bench_style):
        axa.plot(gpus, y, color=color, marker=marker, lw=1.15, ms=4.8,
                 markeredgewidth=0.8,
                 label=rf"${n_million:.1f}\times10^{{6}}$ particles/GPU")
    axa.set_xlabel("Number of GPUs (-)")
    axa.set_ylabel("Time per step (s)")
    axa.set_xticks(gpus)
    # y from 0 (engineering convention) leaves the lower strip empty: the
    # lowest curve (black, 1.0 s) never enters it, so a 2-column legend sits
    # there without touching data or the (a) label
    axa.set_ylim(0, 4.0)
    add_panel_label(axa, "(a)")
    style_axes(axa)

    # (b) strong scaling + ideal line (thin, gray, dashed, below data)
    axb.plot(gpus, gpus, ls="--", lw=1.0, color="gray", zorder=1,
             label="Ideal")
    axb.plot(gpus, speedup, color="black", marker="o", lw=1.15, ms=4.8,
             markeredgewidth=0.8, zorder=2, label="DEMMS")
    axb.set_xlabel("Number of GPUs (-)")
    axb.set_ylabel("Speedup (-)")
    axb.set_xticks(gpus)
    axb.set_ylim(0, 34)
    add_panel_label(axb, "(b)")
    style_axes(axb)

    # one compact frameless legend per panel (category sets differ between
    # panels): (a) lower-left strip below the lowest curve; (b) lower right,
    # the empty corner for a rising speedup curve — both away from the
    # (a)/(b) panel labels
    axa.legend(frameon=False, loc="lower left", ncol=2, fontsize=8)
    axb.legend(frameon=False, loc="lower right", fontsize=8)

    save_publication(fig, str(OUT / "test_b_scaling"))
    print("saved:", OUT / "test_b_scaling.pdf", "+ .png")


if __name__ == "__main__":
    main()
