# -*- coding: utf-8 -*-
"""
contour_plot.py — scalar-field panels with a SHARED colorbar
=============================================================
Hard rule implemented: sibling panels showing the same quantity share one
colormap + normalization (vmin/vmax computed over ALL panels), with a
single colorbar labeled `Variable (unit)`. No per-panel autoscaling.
"""

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np

from matplotlib_base import (add_panel_label, apply_cej_classic_style,
                             cej_size, save_publication, style_axes)


def scalar_panels(fields, X, Y, quantity_label, panel_labels=None,
                  cmap="viridis", diverging=False, basename=None,
                  width="double", ncols=None):
    """Grid of same-quantity scalar panels with one shared colorbar.

    Parameters
    ----------
    fields : list of 2-D arrays — each is one case/instant of the SAME
             quantity (temperature, velocity, solid fraction ...).
    X, Y : 2-D coordinate grids (from np.meshgrid).
    quantity_label : colorbar label WITH unit, e.g. "Temperature (K)".
    diverging : True -> RdBu_r with symmetric zero-centered norm
                (for difference/signed fields).
    """
    apply_cej_classic_style()
    n = len(fields)
    ncols = ncols or min(n, 3)
    nrows = int(np.ceil(n / ncols))
    aspect_h = 1.15 + 0.0  # per-panel near-square; rows stack

    fig, axes = plt.subplots(
        nrows, ncols, figsize=cej_size(width, aspect=ncols / (nrows * 1.05)),
        constrained_layout=True, squeeze=False)
    axes = axes.ravel()

    # global normalization over ALL panels — the hard rule
    vmax_abs = max(np.nanmax(np.abs(f)) for f in fields)
    if diverging:
        norm = mpl.colors.TwoSlopeNorm(vcenter=0.0, vmin=-vmax_abs, vmax=vmax_abs)
        cmap = "RdBu_r"
    else:
        norm = mpl.colors.Normalize(vmin=min(np.nanmin(f) for f in fields),
                                    vmax=max(np.nanmax(f) for f in fields))

    im = None
    for ax, f, lab in zip(axes, fields,
                          panel_labels or [""] * n):
        im = ax.pcolormesh(X, Y, f, cmap=cmap, norm=norm,
                           shading="auto", rasterized=True)
        ax.set_aspect("equal")            # physical space must not be squeezed
        if lab:
            add_panel_label(ax, lab)
        style_axes(ax)

    for ax in axes[n:]:                    # hide unused slots
        ax.set_visible(False)

    cb = fig.colorbar(im, ax=axes[:n], shrink=0.9, pad=0.02)
    cb.set_label(quantity_label)
    cb.outline.set_linewidth(1.0)
    cb.ax.tick_params(labelsize=8.5, direction="in")

    if basename:
        save_publication(fig, basename)
    return fig, axes, cb


if __name__ == "__main__":
    x = np.linspace(0, 1, 120)
    y = np.linspace(0, 0.6, 72)
    X, Y = np.meshgrid(x, y)
    base = 300 + 900 * np.exp(-((X - 0.5) ** 2 + (Y - 0.3) ** 2) / 0.08)
    fields = [base,
              base * (1 - 0.25 * np.exp(-((X - 0.3) ** 2 + (Y - 0.45) ** 2) / 0.05)),
              base * (1 + 0.15 * np.exp(-((X - 0.7) ** 2 + (Y - 0.2) ** 2) / 0.03))]
    scalar_panels(fields, X, Y, "Temperature (K)",
                  panel_labels=["(a)", "(b)", "(c)"],
                  basename="demo_contour")
    print("saved demo_contour.pdf / .png")
