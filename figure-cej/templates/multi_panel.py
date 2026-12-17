# -*- coding: utf-8 -*-
"""
multi_panel.py — uniform (a)(b) multi-panel template
====================================================
Rules enforced here: identical panel geometry, identical fonts, panel
labels, shared x-label row, one legend per figure when categories repeat.
"""

import matplotlib.pyplot as plt

from matplotlib_base import (add_panel_label, apply_cej_classic_style,
                             cej_series, mm_to_inch, save_publication,
                             style_axes, DOUBLE_COLUMN_MM)


def two_panel(panels, suptitle_none=True, basename=None,
              shared_categories=True, legend_loc="best"):
    """Build a uniform (a)(b) two-panel figure.

    Parameters
    ----------
    panels : list of dicts, one per panel:
        {"series": [(x, y, label), ...],
         "xlabel": str, "ylabel": str,
         "panel": "(a)", "legend_loc": optional override}
    shared_categories : True -> draw ONE legend (first panel's handles)
        for the whole figure; False -> per-panel legends.
    """
    apply_cej_classic_style()

    panel_h_mm = 62.0                       # near-square plotting area
    fig, axes = plt.subplots(
        1, len(panels),
        figsize=(mm_to_inch(DOUBLE_COLUMN_MM), mm_to_inch(panel_h_mm + 16)),
        constrained_layout=True)

    handles = None
    for ax, p in zip(axes, panels):
        for i, (x, y, lbl) in enumerate(p["series"]):
            color, marker = cej_series(i)
            ax.plot(x, y, color=color, marker=marker, lw=1.15, ms=4.8,
                    markeredgewidth=0.8, label=lbl)
        ax.set_xlabel(p["xlabel"])
        ax.set_ylabel(p["ylabel"])
        add_panel_label(ax, p.get("panel", ""))
        style_axes(ax)
        if handles is None:
            handles, labels = ax.get_legend_handles_labels()

    if suptitle_none:
        pass  # NO figure title — the caption is the title

    if shared_categories and handles:
        axes[-1].legend(handles, labels, frameon=False,
                        loc=panels[-1].get("legend_loc", legend_loc), ncol=1)
    elif not shared_categories:
        for ax, p in zip(axes, panels):
            ax.legend(frameon=False, loc=p.get("legend_loc", legend_loc))

    if basename:
        save_publication(fig, basename)
    return fig, axes


if __name__ == "__main__":
    import numpy as np
    gpus = np.array([1, 2, 4, 8, 16, 32])
    t_per_gpu = {5.0: 1.00 * gpus ** 0.06,
                 7.5: 1.02 * gpus ** 0.08,
                 10.0: 1.05 * gpus ** 0.11,
                 12.5: 1.10 * gpus ** 0.14}
    two_panel(
        [{"series": [(gpus, v, rf"$ {n:.1f}\times10^{{6}}$ particles/GPU")
                     for n, v in t_per_gpu.items()],
          "xlabel": "Number of GPUs (-)",
          "ylabel": "Time per step (s)",
          "panel": "(a)",
          "legend_loc": "upper left"},
         {"series": [(gpus, t_per_gpu[5.0][0] / t_per_gpu[n], "")
                     for n in t_per_gpu],
          "xlabel": "Number of GPUs (-)",
          "ylabel": "Normalized time per step (-)",
          "panel": "(b)"}],
        shared_categories=True,
        basename="demo_two_panel",
    )
    print("saved demo_two_panel.pdf / .png")
