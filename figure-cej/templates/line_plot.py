# -*- coding: utf-8 -*-
"""
line_plot.py — classic line + marker curve template
====================================================
Usage pattern for parameter studies / performance curves /
experiment-vs-simulation comparisons.

Copy this file's `classic_line_plot` into your script and adapt data/labels;
import matplotlib_base from the same directory.
"""

import matplotlib.pyplot as plt

from matplotlib_base import (apply_cej_classic_style, cej_size, cej_series,
                             save_publication, style_axes)


def classic_line_plot(series, xlabel, ylabel, legend_loc="best",
                      basename=None, width="single", aspect=1.20):
    """Draw a classic engineering line figure.

    Parameters
    ----------
    series : list of (x, y, label) — x/y are 1-D arrays of RAW samples.
             label carries physical meaning, e.g. "100 MPa",
             r"$5.0\\times10^{6}$ particles / GPU", "Experiment".
    xlabel, ylabel : str with units, e.g. "Compaction pressure (MPa)".
    """
    apply_cej_classic_style()
    fig, ax = plt.subplots(figsize=cej_size(width, aspect=aspect),
                           constrained_layout=True)

    for i, (x, y, lbl) in enumerate(series):
        color, marker = cej_series(i)
        ax.plot(x, y, color=color, marker=marker, lw=1.15, ms=4.8,
                markeredgewidth=0.8, label=lbl)

    # experiment-vs-simulation convention (optional):
    #   symbols = experiment, line = simulation — declare in the legend.

    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.legend(loc=legend_loc, ncol=1)
    style_axes(ax)                      # re-assert frame/tick rules

    if basename:
        save_publication(fig, basename)  # -> basename.png (600 dpi)；PDF 需显式 formats=("pdf","png")
    return fig, ax


if __name__ == "__main__":
    # Demo with synthetic, clearly-labeled data
    import numpy as np
    pressure = np.array([0, 50, 100, 150, 200, 250])          # MPa
    porosity_exp = np.array([0.475, 0.392, 0.348, 0.322, 0.305, 0.294])
    porosity_dem = np.array([0.481, 0.401, 0.352, 0.326, 0.309, 0.297])
    classic_line_plot(
        [(pressure, porosity_exp, "Experiment"),
         (pressure, porosity_dem, "DEM")],
        xlabel="Compaction pressure (MPa)",
        ylabel="Porosity (-)",
        legend_loc="upper right",
        basename="demo_line_plot",
    )
    print("saved demo_line_plot.png")
