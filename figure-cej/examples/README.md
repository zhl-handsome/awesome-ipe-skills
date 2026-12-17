# Examples — CHEMICAL_ENGINEERING_CLASSIC test figures

Three validation figures for the rebuilt `figure-cej` skill. All data is
synthetic (demo only). Each script resolves `templates/` relative to this
directory, so they run anywhere the skill is installed.

| Script | Test | What it demonstrates | Output |
|---|---|---|---|
| `classic_line_plot.py` | A | line + marker performance curve, single column (90 mm), 4 classic series, frameless legend | `output/test_a_classic_line.pdf/.png` |
| `scaling_test.py` | B | (a) weak scaling (b) strong scaling + ideal line, double column, `$5.0\times10^{6}$` labels, black ^/red v/green D/blue < | `output/test_b_scaling.pdf/.png` |
| `multi_panel.py` | C | multi-series engineering curves, uniform (a)(b), shared x limits, one shared legend, fixed material identity | `output/test_c_multi_panel.pdf/.png` |

Run (any Python with matplotlib/numpy):

```bash
python classic_line_plot.py
python scaling_test.py
python multi_panel.py
```

QA each script after generating:

```bash
python ../scripts/figure_qa.py classic_line_plot.py
```

The `templates/` directory also contains four runnable module demos
(`line_plot.py`, `scatter_plot.py` incl. parity, `multi_panel.py`,
`contour_plot.py` with shared-normalization colorbar) — run them the same
way from `templates/` to see each template in action.
