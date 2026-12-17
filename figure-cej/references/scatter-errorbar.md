# Scatter, Error Bars, Validation & Parity Plots

## 1. Scatter style

- White (hollow) markers with colored/black edges by default:
  `facecolor="white"`, `edgecolor=color`, `markeredgewidth ≈ 0.8 pt`.
  Hollow markers overlap far more legibly than filled ones.
- Marker size 4–5.5 pt (or `s ≈ 16–25` pt² for `ax.scatter`), uniform within
  a series unless size itself encodes a variable (then it is a bubble-ish
  plot — provide a size legend and reconsider whether a plain scatter is
  clearer).
- Distinct series: distinct marker SHAPES, not just colors (B&W/CVD rule).
- Large point clouds (> 1000): thin the alpha? No — prefer raster-friendly
  small markers with slight alpha only if density structure matters;
  a few hundred points stay solid.

## 2. Uncertainty: check before plotting

Before drawing any dataset, check whether the input carries uncertainty:
standard deviation, standard error, confidence interval, or repeated runs.
If it does, offer/plot error bars — do not silently drop them for a cleaner
look.

- Style: `marker + errorbar`, errorbar linewidth 0.8–1.0 pt, moderate
  `capsize` (2–3 pt), same color as the series.
- State in the caption what the bar means (SD / SEM / 95 % CI).
- Asymmetric bars: `yerr=[lower, upper]`.
- If uncertainty is available but cluttering, alternatives: shaded band
  (`fill_between` with alpha ≈ 0.15–0.2 + thin edge), or an inset magnifier —
  but ask/decide consciously, never by accident.

## 3. Experiment vs simulation

Two canonical encodings (pick one, keep paper-wide):

- experiment = symbols (hollow), simulation = solid/dashed lines — default
- or experiment = filled symbols, simulation = hollow symbols

Either way the legend must declare both (`Experiment`, `DEM`, `CFD`,
`Model`). Same x grid when the comparison is point-by-point.

## 4. Validation figures

- Overlay form: x = independent variable, y = measured quantity; experiment
  symbols + simulation line, one panel per quantity or multi-panel.
- Parity form: x = experiment, y = simulation, one point per sample,
  plus the identity line y = x.
  - Identity line: thin (≈ 1.0 pt) black/gray DASHED, drawn FIRST (below
    data), never outshining the data.
  - Axis limits equal on both sides; tick grids aligned.
  - Optionally a ±10 % / ±20 % band (`fill_between`, very light) when the
    field convention uses it.
  - Report agreement metrics (RMSE, NRMSE, R²) in the caption or a small
    annotation box, not as a figure title.
- Angle of repose / shear cell / compression validation: measured value as a
  horizontal band (mean ± SD, light fill) across the simulation time series.

## 5. Statistical decorations

- No significance stars (`* ** ***`) unless the input includes test results
  or the user explicitly asks for the test and its display.
- No invented error bars (do not fabricate SD from a single run).
