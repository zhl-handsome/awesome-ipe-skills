# DEM / CFD / Particle Figures

These figure types do NOT follow generic statistics-chart logic. White
background always; scalar fields follow the same-normalization hard rule.

## 1. Supported quantities

Particle: velocity, temperature, stress, contact force, coordination number,
displacement, contact pressure, orientation.
Field (CFD/CFD-DEM): fluid velocity, pressure, temperature, species
concentration, solid volume fraction.
Structure: porosity maps, force chains, packing snapshots, PSD.

## 2. Particle rendering

- Background: white. Walls/geometry: neutral gray (`#B0B0B0`-ish) with black
  or dark-gray edges; geometry must not compete with data colors.
- Particle scalar coloring: scientific colormap (colormaps.md), consistent
  with the colorbar.
- Circle/sphere markers: `ax.scatter(..., s=..., c=values, cmap=...,
  edgecolors="none")`; s from the physical diameter when the view is
  physical-space (equal aspect! `ax.set_aspect("equal")` — a squeezed
  packing figure is a scientific error).
- 2D slice of 3D data: state the slice plane in the caption.

## 3. SAME-NORMALIZATION hard rule

Panels (a)(b)(c)… comparing the SAME scalar quantity (temperature, velocity,
pressure, solid fraction…) MUST use:

- the same colormap,
- the same vmin/vmax,
- the same normalization,

with ONE shared colorbar labeled `Variable (unit)` — e.g.
`Velocity (m s$^{-1}$)`, `Temperature (K)`, `Contact force (N)`.
Per-panel autoscaling is prohibited unless the user explicitly requires
independent scales (then each panel needs its own colorbar AND the caption
must warn). Autoscaled siblings visually fabricate differences.

Vmin/vmax choice: a physically meaningful round range covering all panels
(often the global min/max, occasionally clipped to a standard range —
state it).

## 4. Colorbar

- Label = variable + unit, always.
- 4–6 ticks, numbers readable at print size; scientific notation when the
  span needs it (`1.2 × 10⁵`).
- Thin frame (≤ 1 pt), inward or outward consistently with the figure.

## 5. Force chains

- Linewidth ∝ contact force (e.g. `lw = lw_min + k·(F/F_max)`); cap the max
  width (~3 pt) so chains stay elegant.
- Particles: light neutral gray, small; chains: one strong color (black, or
  a single-hue colormap by force magnitude).
- Provide the force scale: either a linewidth legend (`— 1 N  — 0.1 N`) or
  the formula in the caption. No rainbow chains without meaning.

## 6. Vector fields

- Quiver/arrows: uniform length normalization or state the scaling;
  arrow density thinned to stay readable; background = scalar magnitude
  with a muted colormap; colorbar = magnitude + unit.

## 7. CFD-DEM coupling figures

- Solid fraction fields: viridis/cividis; the same-normalization rule
  applies across time instants or cases.
- Drag/heat-transfer validation curves: line-plots.md + scatter-errorbar.md
  rules (experiment symbols vs CFD-DEM line).

## 8. Battery / electrode compaction set

Typical 6-panel grid, one visual language, shared legend:

(a) Porosity (-) vs pressure
(b) Coordination number (-) vs pressure
(c) AM-AM contact area (m² m⁻³) vs pressure
(d) SE-SE contact area (m² m⁻³) vs pressure
(e) Electronic conductivity (S m⁻¹) vs pressure
(f) Ionic conductivity (S m⁻¹) vs pressure

- Materials keep fixed color/marker (Graphite AM / SE / binder) via
  `paper_style.yaml` (multi-panel.md §6).
- Pressure axis identical across panels (same limits, same ticks).
- Each panel: line + marker at sampled pressures; no smoothing of the raw
  packing statistics; scatter from ensemble averaging may carry error bars.

## 9. Snapshots and raster content

DEM/CFD raster renders (particle snapshots, contour images) may be exported
as raster (TIFF/PNG at the artwork dpi tier, publication-requirements.md)
in addition to the vector line-art panels; a fully raster figure keeps
300 dpi+ (halftone) / 500 dpi+ (combination).
