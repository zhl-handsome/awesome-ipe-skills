# Line Plots — the core figure type

## 1. Structure

A parameter-study / performance / scaling line figure is:

- x: the independent physical variable (pressure, time, GPU count, diameter…)
- y: the response (porosity, time, speedup, conductivity…)
- series: cases, distinguished by color + marker (+ line style)

Default command shape:

```python
for i, (x, y, lbl) in enumerate(series):
    color, marker = cej_series(i)        # black ^ / red v / green D / blue < ...
    ax.plot(x, y, color=color, marker=marker, lw=1.15, ms=4.8,
            markeredgecolor=color, markeredgewidth=0.8, label=lbl)
```

## 2. Markers = real sampled points

- Marker sits on every actually-sampled point. Line only connects them.
- Dense series (> ~40 points): keep the line through all points, thin the
  markers with `markevery=N` or `markevery=slice` — do NOT delete data.
- Interpolated or resampled series: line only, no markers (markers on an
  interpolated curve misrepresent the sampling).
- Time series from continuous recording: markers optional; from discrete
  probe outputs (every N steps): markers on.

## 3. Data integrity — hard rule

NEVER, for visual beauty alone:

- spline / Bezier interpolation
- Savitzky–Golay / moving-average smoothing
- polynomial or any curve fitting
- resampling / upsampling

Default is straight line segments between raw samples. If the user EXPLICITLY
requests fit/smoothing: markers = raw data, line = fit, and the legend states
it (`DEM`, `linear fit`). The original data file is never modified; processed
data goes to a new file.

## 4. Multi-series coding

- 1–4 series: classic palette black/red/green/blue, distinct markers each.
- 5–8 series: extend palette (orange, purple, brown, gray) + markers + line
  styles; keep saturation moderate.
- > 8 series in one panel is almost always a design failure — split panels,
  facet by condition, or reduce to what the conclusion needs.

## 5. Legend discipline

- Physical labels with values: `100 MPa`, `$5.0\times10^6$ particles / GPU`,
  `Experiment`, `DEM`, `Model`. Replace generic `S0/S1` unless that is the
  official case name in the paper.
- Order = physical order (low→high pressure, low→high particle count…).
- Single column ≤ 5 series; frameless; positioned in the emptiest corner;
  must not overlap data curves (check the saved file, not the interactive view).

## 6. Axis behavior

- x data stays in true physical order — never reorder for curve aesthetics.
- y limits: choose a clean range around the data; never truncate to
  exaggerate a small difference (e.g. cutting 0–100 to 98–100 to make a 1%
  change look dramatic).
- Log x/y only when the span demands it (decades of range); then ensure
  major tick labels are readable and minor ticks serve reading (they are
  legitimate on log axes).

## 7. Common line-figure recipes

- **Experiment vs simulation**: symbols = experiment, lines = simulation
  (or the reverse — but declare in the legend), same panel, same x grid.
- **Parameter sweep**: x = parameter, series = discrete cases, markers on.
- **Time evolution**: x = time, series = probes/locations; `markevery` to
  keep markers readable.
- **Scaling benchmark**: x = `Number of GPUs (-)` (log2 ticks acceptable),
  y = `Computational time (s)` / `Speedup (-)` / `Parallel efficiency (%)`;
  ideal reference lines (linear speedup, 100 %) as thin gray dashed, never
  outshining data.
