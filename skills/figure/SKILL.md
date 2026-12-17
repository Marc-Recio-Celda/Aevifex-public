---
name: figure
description: Produces co-editable process, pipeline and architecture figures in uncompressed `.drawio` XML edited jointly by human (draw.io GUI) and agent (Python ElementTree), traced strictly to code or data sources and verified at actual print size via headless Chromium. Use when creating or updating technical or scientific figures.
---

# figure

Technical and scientific process diagrams stored as uncompressed `.drawio` XML so human and agent co-edit the same file: the human refines layout visually in draw.io, the agent makes exact programmatic updates by cell ID in Python, and neither overwrites the other's work. For statistical data plots, use your domain visualization script instead.

## Workflow

<!-- not paths: example output file extensions and viewer script names -->

1. **One-sentence objective and audience:** define what a reader must grasp from the figure alone without reading the surrounding paper or report, plus an explicit acceptance checklist.
2. **Trace every element to source:** every box, arrow, external service, threshold and example value comes directly from code, frozen data, or a real execution trace — never memory. Walk one concrete end-to-end example through the pipeline and verify every intermediate value.
3. **Agree on a text flowchart first:** confirm node order, branching conditions and handoffs before laying out coordinates.
4. **Semantic visual encoding:** assign consistent, colorblind-safe semantics with an explicit legend (e.g., blue for LLM calls, slate/grey for deterministic code, orange for human gates, green for verified data/outputs; dashed borders for external resources or out-of-scope systems). Never encode meaning by color alone — pair with line style, badges, or labels.
5. **Author programmatically in uncompressed `.drawio` XML:** edit via Python `xml.etree.ElementTree` using stable, descriptive cell IDs (`step-3-extract`, `gate-human-1`) so later edits modify targeted cells without shifting unrelated geometry.
6. **Verify legibility at actual print/page width:** render and inspect visually until zero labels clip, zero arrows cross text, and effective font size remains legible at the target column width (see below).
7. **Version side-by-side (`-v2`, `-v3`):** never overwrite the previous approved file. For LaTeX inclusion, export cropped vector PDF (`drawio --export --format pdf --crop -o fig.drawio.pdf fig.drawio`) and keep `.drawio`, `.drawio.pdf` and wrapper `.tex` together in one folder per figure.
8. **Respect manual human edits:** when iterating after the human edited in draw.io, check for an unsaved lock file (`$.<name>.drawio.dtmp`) first, diff by cell ID (`diff()`), preserve all human geometry adjustments, and touch only requested cells.

## Print-size legibility rules

- **Scale determines effective font size:** a 1,320 px wide figure scaled onto a 17 cm portrait text column prints 9 px labels at ~3 pt (unreadable); offer landscape (`sidewaysfigure`) or tighten canvas width and increase font sizes so effective print text stays legible.
- **Measure label widths before placing boxes:** compute pixel width with Pillow against Liberation Sans (metric-compatible with Helvetica) before sizing nodes.
- **Always set `fontSize=<n>;` in cell `style`:** HTML font tags alone keep draw.io's default 11 px line spacing.
- **Embedded UI screenshots:** scale by readable body text (target ≥ 0.65× base size); crop to the exact evidence columns and highlight the key row instead of shrinking a full window.
- **Minimal diagram text, full prose in caption:** keep on-figure badges concise and move full explanations and `\cite{...}` references into the caption.

## Headless rendering (Chromium + Playwright)

<!-- not paths: external draw.io viewer filename -->

When draw.io desktop CLI is unavailable, render `.drawio` to PNG/PDF with draw.io's `viewer-static.min.js` inside headless Chromium via Playwright (`new GraphViewer(el, mxUtils.parseXml(xml).documentElement, {highlight: 'none', nav: false, lightbox: false, toolbar: '', border: 10})`, using a block container — never `inline-block` — and printing the extracted `<svg>` on a `@page` sized to its bounding box).

## Python XML helpers

```python
import xml.etree.ElementTree as ET
from PIL import ImageFont

TEXT = "text;html=1;whiteSpace=wrap;strokeColor=none;fillColor=none;fontFamily=Helvetica;"

def load_cells(path):
    tree = ET.parse(path)
    root = tree.getroot().find(".//mxGraphModel/root")
    return tree, root, {c.get("id"): c for c in root.findall("mxCell")}

def text_style(size):
    return f"{TEXT}fontSize={size};"

def label_width(s, size, bold=False):
    face = "Bold" if bold else "Regular"
    font = ImageFont.truetype(
        f"/usr/share/fonts/truetype/liberation/LiberationSans-{face}.ttf", int(size * 10)
    )
    return font.getlength(s) / 10

def diff_drawings(path_a, path_b):
    """Return ('added'|'removed'|'changed', cell_id) between two uncompressed .drawio files."""
    def snap(p):
        r = ET.parse(p).getroot().find(".//mxGraphModel/root")
        return {c.get("id"): ET.tostring(c, encoding="unicode") for c in r.findall("mxCell")}
    a, b = snap(path_a), snap(path_b)
    return [
        ("added" if k not in a else "removed" if k not in b else "changed", k)
        for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)
    ]
```
