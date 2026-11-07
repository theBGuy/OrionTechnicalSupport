# corpus-render

Dev-only renderer that turns the authoring corpus (`corpus/raw/`, Markdown with
YAML front-matter plus metadata-headed YAML site docs) into the mixed-format
artifacts the RAG system ingests (`corpus/rendered/`), plus the generated
`corpus/rendered/manifest.yaml`. The artifacts are committed; this toolchain is
only needed to regenerate them.

| Source | Artifact | Template |
|---|---|---|
| OCM + OMC manuals | born-digital PDF | A classic (title page + linked TOC, 11pt serif) |
| GX500 manuals | born-digital PDF | B dense two-column (9.5pt sans) |
| EP9200 manuals | born-digital PDF | C modern (10.5pt Segoe UI) |
| TSBs | born-digital PDF | M memo (masthead + fields grid) |
| PCNs | born-digital PDF | L letterhead |
| OCM-4.1 guide, TSB-2025-022, TSB-2025-031 | image-only scanned PDF | A / M, rasterized |
| release notes | HTML | RN portal |
| site `.md` docs | HTML | SW site wiki |
| site `.yaml` docs | byte-identical copy | - |
| field notes | plain-text `.eml` (RFC 5322, 8bit, CRLF) | - |

The per-document assignment lives in one table, `config.DOCS`; `render.py`
fails loudly when the corpus census disagrees with it (ids, families, or the
pinned totals pdf 24 / pdf_scanned 3 / html 16 / eml 2 / yaml 9).

## Setup (one time)

The renderer has its own venv so Playwright's Chromium and the render-only
packages never reach the ai-worker runtime venv (`apps/ai-worker/requirements.txt`
stays runtime-only). Pins in `requirements-dev.txt` are the newest releases that
support Python 3.10, the machine interpreter (PyMuPDF 2.x, Pillow 13 and numpy
2.3+ need 3.11+). On this machine `py -3` resolves to 3.12, so name 3.10
explicitly:

```powershell
py -3.10 -m venv tools/corpus-render/.venv      # or: python -m venv ... (python is 3.10.4)
tools/corpus-render/.venv/Scripts/pip install -r tools/corpus-render/requirements-dev.txt
tools/corpus-render/.venv/Scripts/python -m playwright install chromium
```

`.venv/` and `build/` are gitignored.

## Commands (repo root)

```powershell
$PY = "tools/corpus-render/.venv/Scripts/python.exe"
& $PY tools/corpus-render/probe_feasibility.py       # step-0 gate; writes build/probe/PASSED
& $PY tools/corpus-render/render.py                  # full rebuild of corpus/rendered + manifest
& $PY tools/corpus-render/render.py --only ID[,ID]   # re-render named docs (+ manifest)
& $PY tools/corpus-render/render.py --scanned        # re-render only the 3 scanned docs (+ manifest)
& $PY tools/corpus-render/render.py --check          # re-render into build/check, diff vs committed
& $PY tools/corpus-render/render.py --check-outline  # outline == markdown headings, destinations, body text
& $PY tools/corpus-render/render.py --check-bands    # furniture bands + column geometry, every page
& $PY tools/corpus-render/render.py --check-html     # <header>/<nav>/<main>/<footer> discipline
& $PY tools/corpus-render/extract_text.py <file>     # normalized text of one artifact (advisory)
& $PY tools/corpus-render/check_facts.py             # advisory spot-fact gate
```

- `render.py` refuses to write `corpus/rendered` unless `probe_feasibility.py`
  passed against the current tool tree: the marker holds a fingerprint of every
  `*.py`, template and pin, so any code or template edit means re-running the
  probe first. A full rebuild deletes only what it owns (the family
  directories, `manifest.yaml`, `.gitattributes`); `--only`/`--scanned` touch
  just the named files plus the manifest.
- `--check` defines determinism as normalized extracted text + page count +
  per-page span digest (sha256 over font, size, flags and 0.1 pt bbox of every
  span) for born-digital PDFs, page count + per-page pixel digest for scanned
  PDFs, and bytes for HTML/eml/YAML and the manifest. Born-digital PDF bytes
  differ run to run only in Chromium's `/CreationDate`/`/ModDate`; scanned PDFs
  come out byte-identical.
- `--check-outline`: every born-digital PDF's outline equals its markdown
  headings as rendered (inline markup stripped, so ``### 11.2 Common `ocmctl`
  commands`` is expected as `11.2 Common ocmctl commands`), levels and order
  included, first entry the h1; every destination lands inside its heading's
  first line; `content_start_page` matches the first outline page (template A)
  or is 1; body text on pages >= `content_start_page` with bands clipped is
  non-empty.
- `--check-bands`: on every page of every born-digital PDF each text span is
  wholly inside the top 15 mm band, wholly inside the bottom 15 mm band, or
  wholly between them; the band text is exactly the running header
  (`title`, `<document_id> · rev <revision>`) / footer
  (`effective <date> · <status>`, `Page N of M`); body spans stay inside the
  horizontal content box. Template B pages additionally need every table
  (pymupdf `find_tables`) wider than 60% of the content width and every other
  text block wholly in one column.
- `--check-html`: exactly one each of the template's landmarks, no text or
  headings outside them, `<main>` text equal to the markdown body text, no
  content text inside the furniture, and any pre-h1 preamble inside `<main>`
  before the h1 (OCM-4.2.5's revision banner).
- `extract_text.py` / `check_facts.py` normalize with an ADVISORY copy of
  structure contract v2 section 7. The owner is
  `orion_worker.textnorm.normalize_extracted`; the authoritative fidelity gate
  imports that, not this copy. For PDFs under `corpus/rendered`,
  `extract_text.py` skips pages before the manifest's `content_start_page`
  (override with `--start-page`).

## Structure guarantees (structure contract v2) and how they are met

- **Outline (s1)**: `page.pdf(outline=True, tagged=True)`. Only markdown
  headings are heading elements; title page, TOC, masthead, fields grid,
  letterhead and bands are `<div>`s (TOC entries are links at body size).
  `get_toc()` reports outline *depth*, not heading tag: a skipped level
  (h1 -> h3) would read back as level 2. The corpus has no skipped levels and
  `--check-outline` would catch one.
- **Furniture bands (s2)**: page margins 20 mm top/bottom, 18 mm sides (B:
  14 mm); header/footer templates are single-line 8px text measured at
  7.2-10.1 mm from the top and 287.2-290.0 mm (of 297.3) from the top.
- **Nothing above the first anchor (s3)**: templates B/C/M/L put the h1 right
  after their furniture; born-digital docs with pre-h1 markdown content are a
  hard render error (only the scanned and HTML docs have such preambles).
- **content_start_page (s4)**: template A = page of the first outline entry
  (title page + TOC come first), read back from the built PDF; 1 elsewhere.
  TOC page numbers come from a first render pass; the second pass must
  reproduce the same outline pages or the render fails.
- **HTML (s5)**: furniture in `<header>`/`<nav>`/`<footer>`, the whole markdown
  body in `<main>`; no JS, no external resources.
- **Two columns (s8)**: only tables span both columns (`column-span: all`,
  `width: 100%`, full border grid so `find_tables` bboxes follow the borders);
  `<pre>` stays in its column and wraps (`pre-wrap`).

Fact-preserving CSS everywhere: `hyphens: none`, `font-variant-ligatures: none`,
no `text-transform`, no generated content, no letter spacing, no justification,
`pre { white-space: pre-wrap }`, no syntax highlighting. Fonts are pinned to
Windows faces (Georgia/Times New Roman, Arial, Segoe UI, Calibri, Consolas), so
page geometry is stable on this machine.

## Probe findings (step 0, Playwright 1.64.1 / Chromium 156 / PyMuPDF 1.28.2)

- **(a) outline**: tagged output (`StructTreeRoot`, `MarkInfo Marked true`) in
  every template; `get_toc()` returns the headings verbatim, em dash and colon
  included, inline code without backticks. Two Chromium behaviors had to be
  designed around, both now covered by the probe (a soft-wrapped heading in
  every template, and a 120-heading page-end sweep per template):
  - At a soft line wrap inside a heading, Chromium's outline title drops the
    collapsible space (`4.2Administration Guide`). Headings are
    `white-space: pre-wrap`, which keeps it.
  - A heading whose line-height is smaller than its font's ascent+descent
    (Segoe UI: 1.33em) and that gets pushed past a page end leaves a phantom
    fragment: the outline title doubles (`3.7 Do Not Disturb3.7 Do Not
    Disturb`) and the destination points at the previous page. Template C
    headings use line-height 1.4; the other heading fonts sit below 1.14em.
- **(a2) destinations**: every outline entry carries `kind=LINK_GOTO`, its page
  and a point in pymupdf (top-left) coordinates. For borderless headings the
  point is the glyph ink top (baseline minus 0.68-0.76em, 2.0-3.8 pt below
  the span bbox top); for template C's bordered headings it is the border-box
  top-left (y within 0.6 pt of the text top, x at the accent bar, ~11-13 pt
  left of the text). In every case it lies between the heading line's glyph
  top and its baseline; a splitter should therefore assign a line by its
  baseline or vertical centre, not its top edge.
- **(b) scanned reassembly**: 595.92 x 842.88 pt (Chromium's A4) in and out;
  1656 x 2342 px gray JPEG at 200 dpi; no text layer.
- **(c) two columns**: probe tables measure 100% of the content width; every
  non-table block clears the midline by >= 3.5 mm. PyMuPDF merges two
  consecutive lines into one block whenever the second sits within about
  -9..+15 pt vertically of the first, however far apart horizontally. A
  heading stranded at a column bottom with its body at the top of the other
  column at the same height therefore extracts as one block spanning both
  columns (seen once in GX500-4.2-Administration-Guide). Template B wraps each
  heading run plus its first block in an unbreakable `div.keep`, and
  `--check-bands` verifies the full set has no straddling block; an extractor
  that splits a midline-straddling block into lines stays safe if a future
  corpus edit reintroduces the case.
- **(d) explicit-hyphen wrapping**: Chromium breaks after any hyphen, including
  before digits: in 48 placements each, `SBC-2026-A` split as `SBC-|2026-A`
  (10) and `SBC-2026-|A` (3); `OCM-4.2-Installation-Guide` as `OCM-|4.2-...`
  (7), `OCM-4.2-|Installation-Guide` (13), `...-Installation-|Guide` (6);
  `2027-01-15` as `2027-|01-15` (6) and `2027-01-|15` (4). PyMuPDF keeps the
  hyphen at the line end and starts the next line with the remainder; the
  section 7 hyphen-wrap rejoin restores all 144 occurrences. Side effect worth
  knowing: after dash folding the same rule also joins spaced dashes
  (`Five - A` normalizes to `Five -A`), symmetrically for needle and
  haystack, so furniture never uses a lone dash as a value.
- **(e) bands**: header text 7.2-10.1 mm, footer text 287.2-290.0 mm on a
  297.3 mm page, no body span in either band, in all five templates.

## Scanned tier (provisional)

Scanned docs render their normal template plus a diagonal status watermark
(`SUPERSEDED`/`ARCHIVED`, 96pt, one per page, behind content) into
`build/intermediate/` (never shipped), then each page is rasterized gray at
`SCAN.dpi`, rotated by a seeded `uniform(-max_rotation_deg, +max_rotation_deg)`
(bicubic, white fill), given seeded Gaussian noise and JPEG-encoded, and
reassembled with pymupdf at the original page size (`new_page(w, h)` +
`insert_image`), not img2pdf, so page size is pinned by construction. The
result is asserted to have no text layer.

`config.SCAN` is the retune surface: `dpi=200, max_rotation_deg=0.4,
noise_sigma=6.0, jpeg_quality=70, watermark_opacity=0.12`. This package has no
OCR; the extractor package's OCR gate is authoritative. When it reports misses,
retune in contract order **noise_sigma -> watermark_opacity -> max_rotation_deg
-> dpi**, never rewording or dropping a fact, then:

```powershell
& $PY tools/corpus-render/probe_feasibility.py   # config.py changed, so re-pass the gate
& $PY tools/corpus-render/render.py --scanned
```
