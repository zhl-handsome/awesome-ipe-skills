# Publication Requirements (Elsevier artwork rules) vs Style Choices

Two layers, never conflated:

- **Layer A — Publication requirements**: Elsevier artwork guidelines that
  submissions must satisfy.
- **Layer B — CEJ engineering style**: this skill's default look. Elsevier
  accepts several alternatives; our choices are preferences, not mandates.

## Layer A — Elsevier artwork requirements

### Figure widths (design figures at final size)

| Layout | Width |
|---|---|
| Single column | 90 mm |
| 1.5 column | 140 mm |
| Double column | 190 mm |

Never default to 16:9 or `figsize=(16, 9)`. Aspect ratio follows the
information structure.

### Lettering

- Final on-page text ≳ 7 pt for regular text; sub/superscripts ≳ ~6 pt.
- Judge at the size the figure will occupy in the article, not on screen.
- Recommended typefaces include Times / Times New Roman, Arial / Helvetica
  (and similar). (→ our style choice: Times New Roman, Layer B.)

### Line weight

- Curves ≈ 1 pt at final size is the normal publication weight.
- (→ our default 1.1–1.3 pt, Layer B, for robust print legibility.)

### Resolution

| Artwork | Format | Minimum dpi |
|---|---|---|
| Line art (curves, diagrams) | vector preferred (PDF/EPS) | 1000 dpi if raster |
| Combination (line + halftone) | vector + raster mix | 500 dpi |
| Halftone (photos, renders) | raster | 300 dpi |

### File formats

- Vector PDF/EPS for line art (infinitely sharp, editable) — exported only
  on explicit user request.
- This skill's default export: **PNG 600 dpi only**（2026-09-24 用户规则：除非
  用户显式说明，不导出 PDF）.
- TIFF for final submission packages when the journal asks; choose dpi by
  the table above. SVG only as an intermediate editing format, never the
  sole submission output.

### Color modes

- RGB for online review; CMYK if the journal requires it for print
  (colorspace conversion is a submission-stage step).
- Ensure figures remain interpretable in grayscale — Elsevier prints B&W in
  some subscriptions.

## Layer B — Style choices (NOT Elsevier mandates)

| Choice | Rationale |
|---|---|
| Times New Roman + STIX | Matches engineering-journal body text; Elsevier also accepts Arial/Helvetica |
| black/red/green/blue + markers | Traditional Origin-style engineering palette; B&W-safe via markers |
| Inward ticks, left/bottom only | Classic engineering figure look |
| No minor ticks, no grid | Reading calm; minor/grid only when functionally needed |
| Frameless single-column legend | Compact, traditional |
| No in-figure title | The caption is the title |

## Export workflow (every final figure)

```python
save_publication(fig, "fig_x")     # -> fig_x.png (600 dpi)；需 PDF 时 formats=("pdf", "png")
```

- PNG 600 dpi is the default (and only) deliverable unless the user explicitly
  asks for PDF/TIFF (300/500/1000 dpi by artwork type).
- Filename convention: `fig<#>_<short-topic>` consistent with the manuscript.

## Data & files hygiene

- Never modify source CSV/XLSX; processed/derived data → new files.
- Keep one directory per manuscript figure holding: script, data, exports —
  reproducibility is part of submission readiness.
