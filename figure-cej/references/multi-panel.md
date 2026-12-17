# Multi-Panel Figures

## 1. Uniformity contract (hard rules)

All panels in one figure share:

- identical plotting-area size (same width AND height),
- identical font sizes (axis label / tick / legend / panel label),
- identical line widths, marker sizes, legend style,
- identical panel-label position, size, weight,
- restrained, consistent whitespace.

Never let two subplots drift to different sizes (`constrained_layout` +
equal `figsize` per panel keeps this automatically).

## 2. Comparable panels share limits

Panels comparing the same physical quantity (same y meaning) prefer:

- same x limits, same y limits,
- same tick locations when feasible.

Independent quantities may keep independent scales — forcing a shared scale
that squashes one panel flat is worse; split deliberately instead.

## 3. Panel labels

`(a) (b) (c)…` 9–10 pt bold, uniform position (default: top-left inside the
panel). Long per-panel descriptions belong in the caption.

## 4. Legend strategy

- Same categories across panels → ONE shared legend (per-figure), placed in
  a panel's empty corner or a dedicated strip; never repeat identical
  legends per panel.
- A shared legend must not break the classic layout — if it would, a compact
  legend inside the first panel is acceptable.
- Per-panel unique categories → per-panel compact legends.

## 5. Layout mechanics

- Do not stop at `plt.tight_layout()` and assume success. Prefer
  `constrained_layout=True` (handles shared labels, colorbars) or a verified
  `GridSpec`.
- Shared row → shared xlabel written ONCE below the row (not repeated per
  panel); shared column → one ylabel on the left column.
- Colorbar: one shared vertical colorbar right of the panel grid
  (`figure.colorbar(im, ax=axes, ...)`) for the same-quantity case.
- ALWAYS open the saved PDF/PNG (downscaled preview) before delivery to
  check label collisions and alignment.

## 6. Paper-wide consistency (`paper_style.yaml`, optional)

Keep entity → visual identity constant across ALL figures of a paper:

```yaml
materials:
  Graphite AM: {color: black, marker: o}
  SE:          {color: red,   marker: s}
methods:
  Experiment:  {marker: o, line: none}
  DEM:         {line: solid}
  Theory:      {line: dashed}
```

`templates/matplotlib_base.py::load_paper_style()` reads it if present in
the working directory; absence is fine (defaults apply). Never let the same
material change color between figures of one manuscript.

## 7. Typical grids

- 2-panel (side by side): figsize ≈ 7.0 × 3.0–3.2 in (double column).
- 4-panel (2×2): ≈ 7.0 × 6.0 in.
- 6-panel (2×3, electrode compaction set: porosity, coordination number,
  AM-AM contact, SE-SE contact, electronic conductivity, ionic
  conductivity): ≈ 7.0 × 4.6 in with a shared legend; one visual language.
- Vertical stacking beats stretching wide when panels share x.
