# Style Guide — CHEMICAL_ENGINEERING_CLASSIC (the only preset)

The single default profile. Target: a traditional Origin-style
chemical-engineering SCI figure. This file is the authoritative spec;
SKILL.md carries only the condensed table.

## 1. Canvas and geometry

- Figure and axes background: pure white. No gray, no tinted panels.
- Design every figure at its FINAL journal width:
  - single column 90 mm, 1.5 column 140 mm, double column 190 mm
  - helper: `cej_size(width="single", aspect=1.2)` in
    `templates/matplotlib_base.py`; `aspect = width / height` of the whole
    figure
- Default panel aspect (W/H): 1.15–1.35 → single panel ≈ 3.4 × 2.8 in;
  two-panel ≈ 7.0 × 3.0–3.2 in.
- Aspect ratio is decided by information structure, never by screen habit.
  Long series do NOT justify a panoramic canvas: stack panels vertically,
  use `markevery`, or thin the data instead.
- Panel-row limit: a 1×N row of panels may reach W/H ≈ 2.4 (two-panel
  7.0 × 3.0–3.2 in ≈ 2.2–2.4). Single panels stay at 1.15–1.35.
  `12×4`, `16×5`, `20×6` (3.0+) are dashboard layouts and are prohibited
  unless the data structure genuinely demands it (e.g. a long space-time
  profile) — and then the user must be told the trade-off.

## 2. Axes frame (spines)

- Four-sided solid black rectangle: left, right, top, bottom all visible.
- `axes.linewidth` 1.0–1.2 pt, color black, uniform on all four sides.
- Never thin light-gray hairline spines.

## 3. Ticks

- Major ticks: direction IN (`xtick.direction = "in"`), on left and bottom
  ONLY. Top/right spines exist but carry no ticks by default.
- 4–7 major ticks per axis. Avoid dense tick ladders
  (`0 | | | 2 | | | 4 …` visual noise).
- Minor ticks: OFF by default (`xtick.minor.visible = False`). Enable only
  for log scales, spectra, or genuinely high-precision reading, and only on
  the ticked sides.
- All-four-sides ticks are allowed only for specific scientific figures that
  traditionally use them (e.g. some contour maps where coordinates must be
  read on both sides) — state the reason when doing it.

## 4. Grid

- OFF by default (`axes.grid = False`). No whitegrid, no ggplot gray grid.
- Enable only when the user asks, or when reading values off the plot is
  genuinely impossible without it. Then: very light gray, thin, behind data.

## 5. Data lines

- Default linewidth 1.1–1.3 pt. Highlight curve at most 1.4–1.6 pt.
- 2.5–4 pt lines are PPT/dashboard style — prohibited.
- Lines connect original sampled points with straight segments. Never
  spline/Bezier/Savitzky-Golay/moving-average/polynomial fit/resample for
  aesthetics (hard rule; see line-plots.md §3). If the user explicitly asks
  for a fit: markers = raw data, line = fitted curve, legend says so.

## 6. Markers

- Sampled data (parameter studies, scaling tests, validation, experiments,
  discrete simulation outputs) uses marker + line by default.
  Marker = actual sampled point; line = connection / trend.
- Marker cycle: `o s ^ v D < > p h`; size 4–5.5 pt; edge width 0.7–0.9 pt.
- Dense series: keep all points in the line, thin markers with `markevery`
  — never silently drop data points.
- Interpolated/resampled series carry no markers.

## 7. Color

- ≤ 4 series — classic engineering palette, in order:
  1. black `#000000`
  2. red `#E41A1C`
  3. green `#00A83B`
  4. blue `#1747C8`
- Color NEVER carries identity alone: every series also gets a distinct
  marker (and line style as the third channel when needed), so B&W printing
  and red-green color blindness cannot destroy the figure.
  Example pairing: black+`^`, red+`v`, green+`D`, blue+`<`.
- > 4 series — extend with orange, purple, brown, gray at moderate
  saturation, combined with markers and line styles. Never neon, never
  rainbow categorical palettes, never `husl`.
- Same physical entity keeps the same color/marker across the whole paper
  (see `paper_style.yaml` in multi-panel.md §6).

## 8. Line styles

- solid, dashed, dash-dot, dotted; keep dash patterns simple.
- Priority of encoding: color → marker → line style. Do not invent complex
  dash patterns just to differentiate one more series.

## 9. Legend

- `frameon=False`, no shadow, no fancybox, transparent background.
- Compact, inside the axes corner with least data, or just outside when it
  would cover data. ≤ 5 series: single column. Many series: multi-column is
  allowed, but never a dashboard-style wide top bar.
- Handles must show marker + line together (what the reader matches against
  the curve), never color-only patches.
- Labels carry physical meaning: `100 MPa`, `$5.0\times10^6$ particles / GPU`,
  `Experiment`, `DEM`, `Model`. Generic `S0/S1/S2` only when that is the
  official case name.
- Order series by physics (pressure low→high, particle number low→high,
  temperature low→high), never by dict/loop accident.

## 10. Text and labels

- One serif family everywhere (typography.md). No mixing
  Times + Arial + Computer Modern + DejaVu in one figure.
- Axis labels = physical quantity + unit: `Time (s)`, `Pressure (MPa)`,
  `Particle diameter (μm)`, `Velocity (m s$^{-1}$)`. Symbol form `$P$ (MPa)`
  is fine; stay consistent paper-wide.
- NO figure title inside the plot (`set_title` / `suptitle` forbidden for
  body figures) — the caption does that job. **Every figure ships with a bilingual caption (中文 + English) written separately; see SKILL.md "Deliverable rule: bilingual caption, no in-figure title".** Panel labels `(a)(b)(c)…`
  9–10 pt bold, uniform position (top-left inside the panel by default;
  below-panel when matching a reference style), uniform font.
- Long descriptions (`Computational time in weak scaling test`) go in the
  caption, not inside panels — unless the user explicitly asks to reproduce
  a traditional format.

## 11. Multi-panel and DEM/CFD extras

- All panels in one figure: identical plotting-area size, fonts, tick size,
  line width, marker size, legend style, panel labels, restrained whitespace
  (multi-panel.md).
- Panels comparing the same physical quantity prefer identical x/y limits.
- Scalar field panels (temperature, velocity, pressure, solid fraction…)
  comparing cases: same colormap, same vmin/vmax, shared colorbar — hard
  rule (dem-cfd.md §3).

## 12. PROHIBITED by default

Seaborn gray background; ggplot gray background; whitegrid; rainbow; jet;
neon colors; gradient backgrounds; rounded dashboard cards; drop shadows;
glossy effects; infographic layouts; 3D bars; pie/donut/radar/spider;
oversized titles; 16:9 slide canvases; huge whitespace; unnecessary minor
ticks; ticks on all four sides; thick 2–4 pt data lines; automatic curve
smoothing; generic S0/S1 labels when meaningful labels exist; decorative
annotations; chartjunk; dual y-axes (split into panels instead);
axis truncation that exaggerates differences; significance stars not backed
by statistical tests.

If generated output matches anything on this list, fix it before delivery —
do not ship and apologize.

## 13. Anti-reference (what failure looks like)

Reject the figure if it shows: ultra-wide panorama, sans-serif dashboard
look, muted Tableau-10 palette, marker-less pure lines, 2.5 pt strokes,
top/right tick ladders, dense minor ticks, or generic S0–S9 legends. These
are exactly the modern-Matplotlib defaults this skill exists to override.
