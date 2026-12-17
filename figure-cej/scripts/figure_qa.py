# -*- coding: utf-8 -*-
"""
figure_qa.py — CEJ classic-figure quality assurance
====================================================
Two modes:

1. Static analysis of a plotting script (no execution):

       python figure_qa.py my_plot.py

2. Runtime API on a live Figure object (import from a plotting script):

       from figure_qa import qa_figure
       issues = qa_figure(fig)          # prints report, returns issue list

Verdict levels:
  FAIL — violates a hard rule of CHEMICAL_ENGINEERING_CLASSIC
  WARN — suspicious / needs a human decision
  PASS — clean

Static checks are heuristics (regex on source); runtime checks read actual
artist properties. Items that cannot be judged automatically are printed as
a manual checklist at the end.
"""

import argparse
import re
import sys

# UTF-8 console output (Windows GBK terminals)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MM_PER_INCH = 25.4
COLUMN_MM = {"single": 90, "1.5": 140, "double": 190}

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


class Report:
    def __init__(self):
        self.items = []          # (level, code, message)

    def add(self, level, code, msg):
        self.items.append((level, code, msg))

    def merge(self, other):
        self.items.extend(other.items)
        return self

    def dump(self):
        width = max(len(c) for _, c, _ in self.items) if self.items else 4
        n_fail = sum(1 for l, _, _ in self.items if l == "FAIL")
        n_warn = sum(1 for l, _, _ in self.items if l == "WARN")
        for level, code, msg in self.items:
            print(f"[{level:^4}] {code:<{width}}  {msg}")
        print("-" * 60)
        print(f"QA summary: {n_fail} FAIL, {n_warn} WARN, "
              f"{len(self.items) - n_fail - n_warn} PASS")
        print("Verdict:", "REVISE BEFORE DELIVERY" if n_fail else
              ("REVIEW WARNINGS" if n_warn else "LOOKS CLEAN"))
        return n_fail, n_warn


MANUAL_CHECKLIST = """
Manual checklist (cannot be automated — verify by eye on the saved PDF/PNG):
  [ ] white background everywhere (figure + axes)
  [ ] four-sided black frame, uniform weight
  [ ] major ticks inward, left/bottom only
  [ ] markers sit on REAL sampled points (no interpolated markers)
  [ ] no unauthorized smoothing/fitting behind the curves
  [ ] legend does not cover key data
  [ ] series distinguishable in B&W print (color never the only channel)
  [ ] multi-panel: identical panel size/fonts/linewidths/labels
  [ ] same-quantity scalar panels share one colormap + normalization
  [ ] math typesetting correct (5.0 x 10^6 style, units with negative powers)
  [ ] final-size legibility: text >= 7 pt at 90/140/190 mm width
"""

# ---------------------------------------------------------------------------
# static analysis
# ---------------------------------------------------------------------------

def _figsize_inches(src):
    """All figsize=(w, h) literals in the source (inches)."""
    out = []
    for m in re.finditer(r"figsize\s*=\s*\(\s*([\d.]+)\s*,\s*([\d.]+)\s*\)", src):
        out.append((float(m.group(1)), float(m.group(2))))
    return out


def check_static(src):
    r = Report()

    # 1/2. width + panoramic
    sizes = _figsize_inches(src)
    for w, h in sizes:
        w_mm = w * MM_PER_INCH
        ratio = w / h
        if w_mm > 210:
            r.add("FAIL", "width", f"figsize {w}x{h} in = {w_mm:.0f} mm "
                                  f"exceeds double-column 190 mm")
        if ratio > 2.5:
            r.add("FAIL", "panorama", f"figsize {w}x{h} in (W/H={ratio:.2f}) "
                                      f"is a panoramic layout; panel rows stay <= ~2.4")
        elif ratio > 2.2 and w_mm > 100:
            r.add("WARN", "panorama", f"wide figure W/H={ratio:.2f} — two-panel "
                                      f"rows are ~2.2-2.4; single panels 1.15-1.35")
        else:
            r.add("PASS", "width", f"figsize {w}x{h} in ({w_mm:.0f} mm, W/H={ratio:.2f})")

    # 3. figure titles
    if re.search(r"\.suptitle\s*\(", src):
        r.add("FAIL", "title", "suptitle() found — body figures carry no in-figure title")
    for m in re.finditer(r"\.set_title\s*\(\s*[fFrR]?[\"']([^\"']{12,})", src):
        r.add("WARN", "title", f"long ax title: '{m.group(1)[:30]}...' — move to caption")

    # 4. font consistency
    if re.search(r"font\.(family|sans-serif)\s*=.*sans", src) and "cej" not in src.lower():
        r.add("WARN", "font", "sans-serif font set — classic profile is serif/STIX")
    elif "serif" in src or "cej" in src.lower() or "matplotlib_base" in src:
        r.add("PASS", "font", "serif style detected (or matplotlib_base imported)")
    else:
        r.add("WARN", "font", "no explicit serif font setup found")

    # 5. oversized text
    for m in re.finditer(r"fontsize\s*=\s*(\d+)", src):
        if int(m.group(1)) > 13:
            r.add("FAIL", "fontsize", f"fontsize={m.group(1)} pt is PPT-scale (keep 8-11)")
    for m in re.finditer(r"(labelsize|text\.size)\s*=\s*(\d+)", src):
        if int(m.group(2)) > 13:
            r.add("FAIL", "fontsize", f"{m.group(1)}={m.group(2)} pt too large")

    # 6/7. line widths
    for m in re.finditer(r"\blw(?:idth)?\s*=\s*([\d.]+)", src):
        v = float(m.group(1))
        if v > 1.8:
            r.add("FAIL", "lw", f"linewidth={v} — data curves stay 1.1-1.3 (max 1.6)")
        elif v < 0.5:
            r.add("WARN", "lw", f"linewidth={v} very thin — may vanish in print")

    # 8. grid
    if re.search(r"axes\.grid\"\s*:\s*True|\.grid\s*\(\s*True", src):
        r.add("WARN", "grid", "grid enabled — justify or disable")

    # 9. minor ticks
    if re.search(r"minorticks_on|minor\.visible\"\s*:\s*True", src):
        r.add("WARN", "minor", "minor ticks enabled — only for log/spectra")

    # 10. colormaps
    for bad in ("jet", "rainbow", "hsv", "nipy_spectral"):
        if re.search(rf"cmap\s*=\s*[\"']{bad}[\"']", src):
            r.add("WARN", "cmap", f"cmap='{bad}' — prefer viridis/cividis (jet only to match a reference)")

    # 11. units on axis labels
    for m in re.finditer(r"set_[xy]label\s*\(\s*[fFrR]?[\"']([^\"'$]+)[\"']", src):
        lab = m.group(1).strip()
        if lab and not any(ch in lab for ch in "([$/{"):
            r.add("WARN", "unit", f"label '{lab}' has no unit/parenthesis/math")

    # 12. legend frame
    if re.search(r"frameon\s*=\s*True", src):
        r.add("FAIL", "legend", "legend frameon=True — classic legend is frameless")

    # 13. markers present
    n_plots = len(re.findall(r"\.plot\s*\(", src))
    n_markers = len(re.findall(r"marker\s*=|fmt\s*=", src))
    if n_plots and n_markers == 0:
        r.add("WARN", "marker", "plot() calls without markers — sampled data needs marker+line")

    # 14/15. exports
    fmts = set(re.findall(r"savefig\s*\(\s*f?[\"']([\w./-]+)\.(\w+)", src))
    exts = {e for _, e in fmts} | set(re.findall(r"save_publication\s*\(", src) and ["png"])
    if "png" in exts or "pdf" in exts or "eps" in exts or "svg" in exts:
        r.add("PASS", "export", "export present (PNG default; PDF opt-in, 2026-09-24 rule)")
    else:
        r.add("WARN", "export", "no savefig/save_publication export found")
    for m in re.finditer(r"\.png[\"']\s*,\s*dpi\s*=\s*(\d+)", src):
        if int(m.group(1)) < 300:
            r.add("FAIL", "dpi", f"PNG dpi={m.group(1)} < 300")

    # generic S0/S1 legend labels
    if re.search(r"label\s*=\s*[fFrR]?[\"']S\d", src):
        r.add("WARN", "label", "generic S0/S1-style legend label — use physical labels")
    # scientific e-notation in labels
    if re.search(r"label\s*=\s*[fFrR]?[\"'][^\"']*\de-?\d", src):
        r.add("WARN", "notation", "e-notation in a label — use $5.0\\\\times10^{6}$")

    return r


# ---------------------------------------------------------------------------
# runtime API
# ---------------------------------------------------------------------------

def _has_unit(text):
    return any(ch in str(text) for ch in "([$/{") if text else False


def qa_figure(fig, verbose=True):
    """Inspect a live Figure against the classic profile. Returns issues."""
    r = Report()
    w, h = fig.get_size_inches()
    w_mm = w * MM_PER_INCH
    ratio = w / h
    if ratio > 2.5:
        r.add("FAIL", "panorama", f"figure W/H={ratio:.2f} (>2.5)")
    if w_mm > 210:
        r.add("FAIL", "width", f"figure {w_mm:.0f} mm > 190 mm double column")

    for i, ax in enumerate(fig.axes):
        tag = f"ax[{i}]"
        if ax.get_title():
            r.add("FAIL", "title", f"{tag}: ax title '{ax.get_title()[:30]}'")
        if ax.xaxis.get_minorticklabels() and ax.xaxis.get_minorticklocs().size > 0:
            r.add("WARN", "minor", f"{tag}: minor tick labels present")
        if ax.xaxis.get_tick_params().get("top", False):
            r.add("WARN", "ticks", f"{tag}: top ticks enabled")
        if ax.yaxis.get_tick_params().get("right", False):
            r.add("WARN", "ticks", f"{tag}: right ticks enabled")
        if ax.xaxis.get_tick_params().get("direction", "in") != "in":
            r.add("WARN", "ticks", f"{tag}: x ticks not inward")
        for side, spine in ax.spines.items():
            if not spine.get_visible() and side in ("left", "bottom", "top", "right"):
                r.add("WARN", "spine", f"{tag}: {side} spine hidden (classic keeps all four)")
        for axis, setter in (("x", ax.get_xlabel), ("y", ax.get_ylabel)):
            lab = setter()
            if lab and not _has_unit(lab):
                r.add("WARN", "unit", f"{tag}: {axis} label '{lab}' lacks unit/math")
        leg = ax.get_legend()
        if leg is not None and leg.get_frame_on():
            r.add("FAIL", "legend", f"{tag}: legend has a frame")
        lines = ax.get_lines()
        for ln in lines:
            lw = ln.get_linewidth()
            if lw > 1.8:
                r.add("FAIL", "lw", f"{tag}: line lw={lw} too thick")
            if lw < 0.5 and ln.get_marker() == "None":
                r.add("WARN", "lw", f"{tag}: lw={lw} thin without marker")
        if lines and all(ln.get_marker() in ("None", None, "") for ln in lines):
            # all-markerless is suspicious for sampled data;
            # a single markerless sim line beside symbol series is legal
            r.add("WARN", "marker", f"{tag}: every line lacks markers — "
                                    f"sampling points not shown")
    if fig.texts:
        r.add("WARN", "title", "figure-level text (suptitle/text) present")
    if verbose:
        r.dump()
        print(MANUAL_CHECKLIST)
    return r.items


# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="CEJ classic figure QA (static)")
    ap.add_argument("script", help="path to a plotting .py script")
    args = ap.parse_args()
    with open(args.script, "r", encoding="utf-8", errors="replace") as fh:
        src = fh.read()
    rep = check_static(src)
    rep.dump()
    print(MANUAL_CHECKLIST)
    return 0


if __name__ == "__main__":
    sys.exit(main())
