# Bar Plots — use sparingly, style strictly

## 1. When bars are acceptable

Bars are NOT the default. Prefer line+marker (trend vs continuous variable)
or scatter (correlation) whenever they express the data better. Bars are
appropriate when:

- comparing a few discrete, unordered conditions (e.g. 4 contact models at
  one operating point),
- showing composition/parts of a total at discrete states,
- the literature convention for that quantity is a bar chart.

If the x variable is continuous (pressure sweep, time), use a line plot —
not bars.

## 2. Style rules

- White or light-filled bars with solid BLACK edges (edge ≈ 0.8–1 pt).
- No 3D, no gradients, no shadows, no rounded corners, no glossy effects.
- Grouped bars: thin gap within a group, clear gap between groups;
  ≤ 4 bars per group.
- Series colors follow the classic palette; hollow (white-filled, colored
  edge) bars are an excellent B&W-safe alternative for 2–3 series.
- Bar error bars: capsize 2–3 pt, lw 0.8–1.0 pt, same color as bar edge.
- Value labels on bars only when few bars (< ~8) and they add real
  information; 8–9 pt, not on every bar of a crowded chart.

## 3. Baseline integrity

- Bars start at ZERO by default. A bar chart with a non-zero baseline
  exaggerates differences — permitted only with explicit justification
  (e.g. values known to live in [99.9, 100.1] with the delta being the
  point), and then state it in the caption.
- Line plots may use tight y limits chosen around the data — but never
  chosen to dramatize a trend. Check: would a reader estimate the effect
  size correctly from the figure?

## 4. Histograms / distributions

- Histograms (PSD, void-size, contact-force distributions): unfilled or
  light-fill bars with black edges, or a step outline (cleanest).
- Overlaying a fitted distribution (log-normal, Rosin–Rammler): data as
  histogram/step, fit as thin solid curve, legend declares both.
- Comparing distributions across cases: same bin edges for all cases;
  density-normalized (`density=True`) when counts differ.
