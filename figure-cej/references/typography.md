# Typography — serif system, sizes, unit typesetting

## 1. Font stack (cross-platform, no private fonts)

Detection order (first installed wins):

1. Times New Roman      (Windows/macOS, most Linux with msttcorefonts)
2. Liberation Serif     (metric-compatible Times clone, standard on Linux)
3. Nimbus Roman         (URW Times clone, Ghostscript bundle)
4. STIXGeneral          (ships with matplotlib)
5. DejaVu Serif         (matplotlib ultimate fallback)

`templates/matplotlib_base.py` probes the system via
`matplotlib.font_manager` and builds the `font.serif` list automatically —
silently, without downloading, copying, or erroring. Never rely on a private
`.ttf` on the user's machine.

Math: `mathtext.fontset = "stix"` (visually consistent with Times; no LaTeX
install needed). Do NOT set `text.usetex = True` — it pulls in Computer
Modern and breaks family unity.

## 2. One family everywhere

Axis labels, ticks, legend, panel labels, annotations, colorbar labels —
all the same serif family. Forbidden mixtures:

- axis = Times, legend = Arial
- math = Computer Modern
- annotation = DejaVu Sans

(the default Matplotlib pitfall when mathtext/usetex settings are left
inconsistent).

## 3. Size system (sized for the FINAL printed width)

Sizes are chosen so that after scaling the figure into 90/140/190 mm the
surviving text is ≳ 7 pt (sub/superscripts ≳ 6 pt). Judge sizes at final
print size, never at screen zoom.

| Role | Generation size (when figure is built at final width) |
|---|---|
| Axis label | 9–11 pt |
| Tick label | 8–9 pt |
| Legend | 8–9 pt |
| Panel label (a)(b)(c) | 9–10 pt bold |
| Annotation | 8–9 pt |

Never default to 14/16/18/20 pt — those are slide sizes. If the figure is
generated at a magnification factor (e.g. 2× the printed size for font
crispness), scale every font by the same factor and verify the final ratio.

## 4. Units on axes (mandatory)

Every axis label = quantity + unit:

```
Time (s)                    Mass (kg)
Pressure (MPa)              Particle diameter (μm)
Velocity (m s$^{-1}$)       Temperature (K)
Effective conductivity (S m$^{-1}$)
```

Symbol forms `$P$ (MPa)` or `Pressure, $P$ (MPa)` — pick one convention and
keep it paper-wide. Dimensionless quantities get `(-)`:
`Solid volume fraction (-)`, `Speedup (-)`.

Unit styles: negative powers (`m s$^{-1}$`) are the common engineering-journal
form; slash form (`m/s`) is acceptable — stay consistent.

## 5. Panel labels

- `(a)`, `(b)`, `(c)`, `(d)` — 9–10 pt, bold, uniform across the figure.
- Default position: top-left inside the panel (just below the top spine,
  left of the first legend entry zone).
- Below-panel position is allowed when matching a target reference style.
- One short condition sub-label next to the panel label is acceptable
  (e.g. `(a) 200 MPa`); long descriptions belong in the caption.

## 6. No in-figure titles

Body figures carry no title — `ax.set_title()` and `fig.suptitle()` stay
unused. The figure caption in the manuscript is the title. (Exception: none
for line plots; slide/poster figures are out of this skill's scope.)

## 7. Special characters

- Minus sign: keep `axes.unicode_minus = False` (use the ASCII hyphen-minus
  in ticks; STIX renders math minus in mathtext).
- μ: prefer mathtext `$\mu$m` or the Unicode `μm` with the serif font —
  verify the chosen font contains the glyph (DejaVu does; Times does).
- Degree: `°C` directly, or `$^{\circ}$C` in mathtext.
- En-dashes in ranges: `0–100` (Unicode) or `$0{-}100$`.
