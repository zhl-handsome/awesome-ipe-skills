# -*- coding: utf-8 -*-
"""
scatter_plot.py — scatter with error bars, and parity (validation) template
===========================================================================
"""

import matplotlib.pyplot as plt
import numpy as np

from matplotlib_base import (apply_cej_classic_style, cej_size, cej_series,
                             save_publication, style_axes)


def scatter_errorbar(x, y, yerr=None, label="", ax=None,
                     basename=None, xlabel="", ylabel="", width="single"):
    """Scatter with optional error bars; hollow markers, colored edges."""
    apply_cej_classic_style()
    if ax is None:
        _, ax = plt.subplots(figsize=cej_size(width, aspect=1.20),
                             constrained_layout=True)
    color, marker = cej_series(0)
    ax.errorbar(x, y, yerr=yerr, fmt=marker, ms=4.8,
                mfc="white", mec=color, mew=0.8,   # hollow: white fill
                ecolor=color, elinewidth=0.9, capsize=2.5,
                color=color, lw=0, label=label)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    if label:
        ax.legend(frameon=False)
    style_axes(ax)
    if basename:
        save_publication(ax.figure, basename)
    return ax


def parity_plot(exp, sim, unit="", basename=None, width="single"):
    """Validation parity plot: sim vs exp + thin gray dashed y=x line.

    exp, sim : 1-D arrays, same length, same quantity.
    unit     : str, e.g. "Angle of repose (°)".
    """
    apply_cej_classic_style()
    fig, ax = plt.subplots(figsize=cej_size(width, aspect=1.0),
                           constrained_layout=True)

    lo = float(min(exp.min(), sim.min()))
    hi = float(max(exp.max(), sim.max()))
    pad = 0.05 * (hi - lo)
    lim = (lo - pad, hi + pad)

    # identity line FIRST (below data), thin gray dashed, never dominant
    ax.plot(lim, lim, ls="--", lw=1.0, color="gray", zorder=1, label="$y = x$")

    ax.plot(exp, sim, marker="o", ms=4.8, lw=0, mfc="white", mec="black",
            mew=0.8, zorder=2, label="DEM vs experiment")

    ax.set_xlim(lim)
    ax.set_ylim(lim)
    ax.set_aspect("equal")
    ax.set_xlabel(f"Experiment, {unit}")
    ax.set_ylabel(f"Simulation, {unit}")
    ax.legend(frameon=False, loc="upper left")
    style_axes(ax)
    if basename:
        save_publication(fig, basename)
    return fig, ax


if __name__ == "__main__":
    rng = np.random.default_rng(0)
    exp = np.array([22.1, 24.5, 26.8, 29.3, 31.0, 33.6])
    sim = exp * (1 + rng.normal(0, 0.03, exp.size))
    parity_plot(exp, sim, unit="Angle of repose (°)",
                basename="demo_parity")
    print("saved demo_parity.pdf / .png")
