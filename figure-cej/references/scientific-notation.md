# Scientific Notation & Math Typesetting

## 1. Numbers in labels/legends

Never display `5.0e6`, `1e-3`, `2.5E4`. Use mathtext:

```python
label = r"$5.0\times10^{6}$ particles / GPU"
label = r"$1.0\times10^{-3}$"
```

If the value is a legend label, the multiplier syntax above; if it is an
annotation, same mathtext.

## 2. Tick scientific notation

Preferred for large/small spans: real power-of-ten axis (classic look):

```python
ax.yaxis.set_major_formatter(mpl.ticker.FuncFormatter(
    lambda v, _: r"$%d$" % (v / 1e6) if v != 0 else "0"))
ax.set_ylabel(r"Heat flux (MW m$^{-2}$)")   # scale absorbed into the unit
```

Alternatives, in order of preference:

1. Scale absorbed into the unit (`MW m$^{-2}$`, `MPa` instead of `Pa`) —
   cleanest, classic engineering form.
2. `ScalarFormatter` with `set_powerlimits((-2, 3))` — shows a single
   `×10⁶` offset; acceptable, keep the offset text in serif/STIX (it is
   mathtext-rendered automatically).
3. Per-tick mathtext via FuncFormatter (full control).

Avoid the raw default `1e6` offset text — if it survives (font fallback
issue), wrap the ticks explicitly as in the example above.

## 3. Units with negative powers

Engineering journals commonly typeset units with negative exponents:

- `m s$^{-1}$`, `W m$^{-2}$ K$^{-1}$`, `S m$^{-1}$`, `kg m$^{-3}$`
- Alternative slash form `W/(m²·K)` acceptable; ONE convention paper-wide.
- `\mathrm{}` wraps multi-letter units when composing larger expressions:
  `r"$k_{\mathrm{eff}}$ (S m$^{-1}$)"`.

## 4. Symbols and subscripts

- Variables italic (mathtext default): `$P$`, `$T$`, `$d_{\mathrm{p}}$`
  (the `p` in `d_p` is descriptive → upright via `\mathrm{}`).
- Sub/superscripts stay ≥ ~6 pt at final size; avoid deeply nested scripts.
- Greek: `$\mu$m`, `$\Delta P$ (Pa)`, `$\varepsilon$ (-)`.

## 5. Spacing rules

- Thin space between number and unit in text annotations (`5 MPa`).
- Multiplication dot or thin space between compound units
  (`N\,\mathrm{m}`, `m s$^{-1}$`).
- Percent: `Parallel efficiency (%)`; dimensionless: `(-)`.

## 6. Checklist

- [ ] No `e`/`E` notation anywhere on the figure
- [ ] Units on every axis, colorbar, and annotation that carries a quantity
- [ ] One unit convention paper-wide
- [ ] mathtext used for all math; STIX fontset active; no Computer Modern
