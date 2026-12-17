# -*- coding: utf-8 -*-
"""
matplotlib_base.py — CHEMICAL_ENGINEERING_CLASSIC style engine
==============================================================
The single source of truth for the CEJ classic look. Import this module
instead of re-writing rcParams in every script:

    from matplotlib_base import (apply_cej_classic_style, cej_style,
                                 cej_size, cej_series, save_publication,
                                 add_panel_label)

Design decisions:
  * Cross-platform serif: probe installed fonts (Times New Roman ->
    Liberation Serif -> Nimbus Roman -> STIXGeneral -> DejaVu Serif);
    silent fallback, no downloads, no private font files.
  * Never destroys the caller's global rcParams permanently:
    apply_cej_classic_style() can be undone with restore_style();
    cej_style() is a context manager.
  * STIX mathtext (Times-matching math, no LaTeX install, no usetex).
"""

from contextlib import contextmanager

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import font_manager

# ---------------------------------------------------------------------------
# 1. Fonts — cross-platform fallback
# ---------------------------------------------------------------------------

_SERIF_CANDIDATES = [
    "Times New Roman",   # Windows / macOS
    "Liberation Serif",  # Linux metric-compatible Times
    "Nimbus Roman",      # URW Times clone
    "STIXGeneral",       # bundled with matplotlib
    "DejaVu Serif",      # ultimate fallback
]


def detect_serif_font():
    """Return the first installed candidate font name (str)."""
    installed = {f.name for f in font_manager.fontManager.ttflist}
    for name in _SERIF_CANDIDATES:
        if name in installed:
            return name
    return _SERIF_CANDIDATES[-1]  # DejaVu Serif ships with matplotlib


def serif_stack():
    """Ordered font.serif list: detected font first, remaining as fallback."""
    primary = detect_serif_font()
    return [primary] + [f for f in _SERIF_CANDIDATES if f != primary]


# ---------------------------------------------------------------------------
# 2. Column widths / geometry
# ---------------------------------------------------------------------------

MM_PER_INCH = 25.4
SINGLE_COLUMN_MM = 90.0
ONE_HALF_COLUMN_MM = 140.0
DOUBLE_COLUMN_MM = 190.0

COLUMN_MM = {
    "single": SINGLE_COLUMN_MM,
    "1.5": ONE_HALF_COLUMN_MM,
    "one_half": ONE_HALF_COLUMN_MM,
    "double": DOUBLE_COLUMN_MM,
}


def mm_to_inch(mm):
    """Millimeters -> inches."""
    return mm / MM_PER_INCH


def cej_size(width="single", aspect=1.20, height_mm=None):
    """Figure size (inches) for a journal-width figure.

    Parameters
    ----------
    width : "single" | "1.5" | "double" | float (mm)
        Target journal column width (90 / 140 / 190 mm presets, or any mm).
    aspect : float
        ASPECT = FIGURE WIDTH / FIGURE HEIGHT (whole figure, not axes).
        Classic panels are near-square: 1.15–1.35 for one panel.
    height_mm : float, optional
        Overrides the aspect-derived height.
    """
    if isinstance(width, str):
        try:
            w_mm = COLUMN_MM[width.lower()]
        except KeyError:
            raise ValueError(f"width must be one of {list(COLUMN_MM)} or mm (float)")
    else:
        w_mm = float(width)
    h_mm = float(height_mm) if height_mm is not None else w_mm / aspect
    return (mm_to_inch(w_mm), mm_to_inch(h_mm))


# ---------------------------------------------------------------------------
# 3. Classic palette / markers / series
# ---------------------------------------------------------------------------

CEJ_COLORS = [
    "#000000",  # black
    "#E41A1C",  # red
    "#00A83B",  # green
    "#1747C8",  # blue
    "#E87E04",  # orange   (5th+ series)
    "#7B4FA0",  # purple
    "#8B5A2B",  # brown
    "#808080",  # gray
]
CEJ_MARKERS = ["o", "s", "^", "v", "D", "<", ">", "p", "h"]
CEJ_LINESTYLES = ["-", "--", "-.", ":"]


def cej_series(i):
    """(color, marker) for series index i — classic pairing by design.

    First four pair the classic hues with distinctly-shaped markers
    (black o, red s, green ^, blue v style cycling is avoided: shape order
    is fixed so series i looks identical in every figure of a paper).
    """
    return CEJ_COLORS[i % len(CEJ_COLORS)], CEJ_MARKERS[i % len(CEJ_MARKERS)]


# ---------------------------------------------------------------------------
# 4. rc engine
# ---------------------------------------------------------------------------

def _cej_rc():
    """Build the full CHEMICAL_ENGINEERING_CLASSIC rcParams dict."""
    return {
        # typography — one serif family + STIX math everywhere
        "font.family": "serif",
        "font.serif": serif_stack(),
        "mathtext.fontset": "stix",
        "font.size": 10.0,
        "axes.labelsize": 10.0,          # axis label 9–11 pt
        "axes.titlesize": 10.0,
        "xtick.labelsize": 8.5,          # tick 8–9 pt
        "ytick.labelsize": 8.5,
        "legend.fontsize": 8.5,
        "figure.titlesize": 10.0,
        "axes.unicode_minus": False,
        # editable text in vector exports
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        # canvas — pure white, no grid
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "axes.grid": False,
        # frame — four-sided black box
        "axes.linewidth": 1.1,
        "axes.edgecolor": "black",
        "axes.spines.left": True,
        "axes.spines.right": True,
        "axes.spines.top": True,
        "axes.spines.bottom": True,
        # ticks — inward, left/bottom only, no minors
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.top": False,
        "ytick.right": False,
        "xtick.minor.visible": False,
        "ytick.minor.visible": False,
        "xtick.major.size": 4.0,
        "ytick.major.size": 4.0,
        "xtick.major.width": 1.0,
        "ytick.major.width": 1.0,
        "xtick.color": "black",
        "ytick.color": "black",
        # lines / markers — thin curves, markers on sampled points
        "lines.linewidth": 1.15,
        "lines.markersize": 4.8,
        "lines.markeredgecolor": "auto",
        "lines.markeredgewidth": 0.8,
        # legend — frameless, compact
        "legend.frameon": False,
        "legend.handlelength": 2.0,
        "legend.handletextpad": 0.6,
        "legend.labelspacing": 0.4,
        "legend.borderaxespad": 0.5,
        "legend.columnspacing": 1.2,
        # export
        "savefig.bbox": "tight",
        "savefig.dpi": 600,
    }


def apply_cej_classic_style():
    """Apply the classic profile to the CURRENT global rcParams.

    Returns a restore callable so callers can undo it (scripts that must not
    leak style changes). Prefer `with cej_style():` for scoped use.
    """
    snapshot = dict(mpl.rcParams)
    mpl.rcParams.update(_cej_rc())
    return lambda: mpl.rcParams.update(snapshot)


@contextmanager
def cej_style():
    """Context manager: `with cej_style(): ...` — restores on exit."""
    snapshot = dict(mpl.rcParams)
    mpl.rcParams.update(_cej_rc())
    try:
        yield
    finally:
        mpl.rcParams.update(snapshot)


# Convenience alias matching the historical name
apply_cej_style = apply_cej_classic_style


def style_axes(ax):
    """Post-hoc enforcement on an Axes (covers style drift after plotting).

    Safe to call on axes created under the rc profile; it re-asserts the
    frame/tick rules that some library (seaborn, pandas) may have changed.
    """
    for side in ("left", "right", "top", "bottom"):
        ax.spines[side].set_visible(True)
        ax.spines[side].set_color("black")
        ax.spines[side].set_linewidth(1.1)
    ax.tick_params(direction="in", top=False, right=False,
                   which="both", colors="black")
    ax.minorticks_off()
    ax.set_facecolor("white")
    ax.grid(False)
    return ax


# ---------------------------------------------------------------------------
# 5. Panel labels & export
# ---------------------------------------------------------------------------

def add_panel_label(ax, text="(a)", x=0.03, y=0.95, fontsize=10, weight="bold"):
    """Place a bold panel label at axes-fraction (x, y) — default top-left."""
    ax.text(x, y, text, transform=ax.transAxes,
            fontsize=fontsize, fontweight=weight, va="top", ha="left")
    return ax


def save_publication(fig, basename, formats=("png",), dpi=600):
    """Export publication deliverables: PNG (600 dpi) ONLY by default
    （2026-09-24 用户规则：除非用户显式说明，不导出 PDF）。

    Vector/raster extras are opt-in:
        save_publication(fig, stem, formats=("pdf", "png"), dpi=600)
        save_publication(fig, stem, formats=("pdf", "png", "tiff"), dpi=500)
    (dpi per artwork type: line 1000 / combination 500 / halftone 300).
    """
    for ext in formats:
        fig.savefig(f"{basename}.{ext}", dpi=dpi, bbox_inches="tight")
    return basename


# ---------------------------------------------------------------------------
# 6. Optional paper-wide identity (paper_style.yaml)
# ---------------------------------------------------------------------------

def load_paper_style(path="paper_style.yaml"):
    """Read optional per-paper entity styles.

    Expected schema (all optional):
        materials:
          Graphite AM: {color: black, marker: o}
          SE:          {color: red,   marker: s}
        methods:
          Experiment:  {marker: o, line: none}
          DEM:         {line: solid}

    Returns {} when the file is absent. Requires PyYAML only when used.
    """
    import os
    if not os.path.exists(path):
        return {}
    import yaml  # optional dependency, only punished when file exists
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}
