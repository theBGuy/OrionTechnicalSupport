"""Step-0 feasibility probe for the corpus renderer. Renders throwaway samples
into build/probe/ through the production templates and verifies:

  (a)  Playwright page.pdf(outline=True, tagged=True) yields a tagged PDF whose
       outline pymupdf get_toc() reads back as exactly the markdown headings
       (text verbatim incl. em dash, colon, inline code and a soft-wrapped
       heading; levels; order) -- every template, plus a page-end sweep of 120
       headings pushed across page/column ends.
  (a2) every get_toc(simple=False) entry carries a destination page and a point
       whose y is within a few pt of that heading's text top on that page.
  (b)  scanned-page reassembly keeps the source page size (within 0.5 pt).
  (c)  template B: tables span > 60% of the content width; every other text
       block lies wholly in one column.
  (d)  observation: how Chromium wraps explicit-hyphen tokens near a line end,
       and that the contract v2 section 7 hyphen-wrap rejoin restores them.
  (e)  every template: header/footer spans lie inside their 15 mm bands, body
       spans outside both.

On success writes build/probe/PASSED (the tool-tree fingerprint), which
render.py requires before writing corpus/rendered.
"""
from __future__ import annotations

import importlib.metadata
import re
import sys
from pathlib import Path
from typing import Any

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render  # noqa: E402
from config import GEOMETRY, MM, PDF_TEMPLATES, PROBE_DIR, PROBE_MARKER, SCAN, tool_fingerprint  # noqa: E402
from extract_text import normalize_extracted  # noqa: E402

EM = "\N{EM DASH}"
H1 = f"Probe Manual {EM} Outline Check: Alpha"
H2 = f"Section Two {EM} Scope: Beta"
H3 = f"Detail Three {EM} Range: Gamma"
# Long enough to soft-wrap in every template, so (a) covers the wrap-point
# space that Chromium's outline drops unless headings are pre-wrap.
H_WRAP = (f"Section Five {EM} A Deliberately Long Heading That Has To Wrap Across Two "
          f"Lines In Every Template: Omega")

PROBE_META: dict[str, Any] = {
    "document_id": "PROBE-0001",
    "title": "Probe Manual Outline Check",
    "document_type": "current_product_manual",
    "product": "PROBE",
    "applicable_versions": ["1.0"],
    "revision": "1",
    "effective_date": "2026-01-01",
    "status": "current",
    "supersedes": [],
    "superseded_by": None,
    "authority_level": 80,
    "site_scope": "COMMON",
}


def _filler(n: int, tag: str) -> str:
    return "\n\n".join(
        f"Filler paragraph {tag}-{i} is neutral probe text that occupies space so the "
        f"layout runs across columns and pages without carrying any corpus fact."
        for i in range(1, n + 1))


PROBE_MARKDOWN = f"""# {H1}

{_filler(3, "intro")}

## {H2}

{_filler(6, "two")}

| Column one | Column two | Column three |
|---|---|---|
| alpha cell | beta cell | gamma cell |
| delta cell | epsilon cell | zeta cell |

> **Warning:** Probe warning callout text.

```
probe-tool --mode check
  status line ...................................... OK  (probe fenced line)
```

### {H3}

{_filler(10, "three")}

### Common `probectl` commands

{_filler(8, "four")}

## Section Four

{_filler(12, "five")}

> **Note:** Probe note callout text.

## {H_WRAP}

{_filler(4, "six")}
"""


def probe_outline(template: str, path: Path, expected: list[tuple[int, str]]) -> list[str]:
    """(a) + (a2) for one rendered probe PDF."""
    problems: list[str] = []
    with pymupdf.open(path) as doc:
        cat = doc.pdf_catalog()
        tagged = doc.xref_get_key(cat, "StructTreeRoot")[0] != "null"
        mark_info = doc.xref_get_key(cat, "MarkInfo")[1]
        got = [(lvl, title) for lvl, title, _ in doc.get_toc()]
        print(f"  (a) template {template}: StructTreeRoot present={tagged} MarkInfo={mark_info}; "
              f"outline {len(got)} entries")
        for lvl, title in got:
            print(f"        L{lvl} {title!r}")
        if not tagged:
            problems.append(f"(a) {template}: no StructTreeRoot (tagged=True ignored)")
        if got != expected:
            problems.append(f"(a) {template}: outline {got!r} != headings {expected!r}")
        worst_dy, worst_dx = 0.0, 0.0
        for d in render.outline_destinations(doc):
            if d.dest is None or d.line is None:
                problems.append(f"(a2) {template}: {d.title!r}: {d.problem}")
                continue
            (tx, ty), (lx, top, base) = d.dest, d.line
            if d.title == H_WRAP:
                wrapped = normalize_extracted(d.first_line_text) != normalize_extracted(d.title)
                print(f"  (a) template {template}: long heading soft-wrapped={wrapped}, first line "
                      f"{d.first_line_text!r}")
                if not wrapped:
                    problems.append(f"(a) {template}: the long probe heading did not wrap")
            worst_dy = max(worst_dy, abs(ty - top))
            worst_dx = max(worst_dx, abs(tx - lx))
            print(f"  (a2) {template} p{d.page} L{d.level} dest=({tx:.1f},{ty:.1f}) text "
                  f"top-left=({lx:.1f},{top:.1f}) baseline={base:.1f} dy={ty - top:+.1f}pt "
                  f"dx={tx - lx:+.1f}pt  {d.title[:32]!r}")
            if d.problem:
                problems.append(f"(a2) {template}: {d.title!r}: {d.problem}")
        print(f"  (a2) template {template}: max |dy| {worst_dy:.1f}pt, max |dx| {worst_dx:.1f}pt")
    return problems


def _sweep_markdown() -> str:
    """120 headings separated by bodies of varying length, so headings land
    at many positions relative to page (and column) ends. No level is
    skipped: get_toc reports outline depth, so h1 -> h3 would read back as 2."""
    words = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu".split()
    parts = ["# Page End Sweep\n"]
    for s in range(1, 121):
        n = (s * 7) % 23 + 1
        parts.append(f"{'##' if s % 3 == 1 else '###'} {s}.0 Sweep Heading Number {s}\n")
        parts.append(" ".join(words[(s + i) % 12] for i in range(n * 9)) + ".\n")
    return "\n".join(parts)


def probe_page_end_sweep(template: str, chromium: render.Chromium) -> list[str]:
    """(a)/(a2) under fragmentation: headings pushed across page ends must keep
    verbatim outline titles and destinations on the page holding their text."""
    text = _sweep_markdown()
    mdoc = render.pdf_markdown(text, template)
    pdf = render.render_pdf(PROBE_META, mdoc, template, chromium)
    path = PROBE_DIR / f"probe-sweep-{template}.pdf"
    path.write_bytes(pdf)
    with pymupdf.open(path) as doc:
        got = [(lvl, title) for lvl, title, _ in doc.get_toc()]
        want = [(h.level, h.text) for h in mdoc.headings]
        bad_titles = sum(1 for a, b in zip(got, want) if a != b) + abs(len(got) - len(want))
        bad_dests = [d for d in render.outline_destinations(doc) if d.problem]
        print(f"  (a) template {template} page-end sweep: {doc.page_count} pages, {len(want)} "
              f"headings, title mismatches {bad_titles}, destination problems {len(bad_dests)}")
    problems = [f"(a) {template} sweep: {bad_titles} outline titles differ"] if bad_titles else []
    return problems + [f"(a2) {template} sweep: {d.title!r}: {d.problem}" for d in bad_dests]


def probe_bands(template: str, path: Path, meta: dict[str, Any]) -> list[str]:
    """(e) every page of one rendered probe PDF."""
    problems: list[str] = []
    band = 15.0 * MM
    with pymupdf.open(path) as doc:
        top_y, bot_y = [], []
        for page in doc:
            problems += [f"(e) {template} p{page.number + 1}: {p}"
                         for p in render.band_problems(page, meta, template)]
            for s in render._spans(page):
                if s["bbox"][3] <= band:
                    top_y += [s["bbox"][1], s["bbox"][3]]
                elif s["bbox"][1] >= page.rect.y1 - band:
                    bot_y += [s["bbox"][1], s["bbox"][3]]
            h = page.rect.height
        print(f"  (e) template {template}: {doc.page_count} pages; header text y {min(top_y) / MM:.1f}-"
              f"{max(top_y) / MM:.1f} mm (band 0-15), footer text y {min(bot_y) / MM:.1f}-"
              f"{max(bot_y) / MM:.1f} mm (band {(h - band) / MM:.1f}-{h / MM:.1f}); "
              f"band violations: {len(problems)}")
    return problems


def probe_columns(path: Path) -> list[str]:
    """(c) template B column separability."""
    problems: list[str] = []
    with pymupdf.open(path) as doc:
        h1_size = max(s["size"] for s in render._spans(doc[0]))
        clearance = float("inf")
        side = GEOMETRY["B"].side_mm * MM
        tables = []
        for page in doc:
            col, c = render.column_problems(page, "B", h1_size)
            clearance = min(clearance, c)
            problems += [f"(c) p{page.number + 1}: {p}" for p in col]
            content_w = page.rect.width - 2 * side
            tables += [(page.number + 1, pymupdf.Rect(t.bbox).width / content_w)
                       for t in page.find_tables().tables]
        if not tables:
            problems.append("(c) find_tables found no table in the template B probe")
        print(f"  (c) template B: tables (page, share of content width): "
              f"{[(p, f'{w:.0%}') for p, w in tables]}; min non-table block clearance from "
              f"midline {clearance / MM:.1f} mm; straddlers: {len(problems)}")
    return problems


def probe_scan(path: Path) -> list[str]:
    """(b) rasterize + rebuild keeps the page size."""
    problems: list[str] = []
    data = render.scan_pdf(path.read_bytes(), "PROBE-0001")
    out = PROBE_DIR / "probe-scanned.pdf"
    out.write_bytes(data)
    with pymupdf.open(path) as src, pymupdf.open(out) as scanned:
        for a, b in zip(src, scanned, strict=True):
            dw, dh = abs(a.rect.width - b.rect.width), abs(a.rect.height - b.rect.height)
            if dw > 0.5 or dh > 0.5:
                problems.append(f"(b) page {a.number + 1}: {a.rect} -> {b.rect}")
        img = scanned[0].get_images(full=True)[0]
        print(f"  (b) source page {src[0].rect.width:.2f} x {src[0].rect.height:.2f} pt -> rebuilt "
              f"{scanned[0].rect.width:.2f} x {scanned[0].rect.height:.2f} pt; image {img[2]}x{img[3]} px "
              f"at {SCAN.dpi} dpi; text layer chars: "
              f"{sum(len(p.get_text().strip()) for p in scanned)}; size mismatches: {len(problems)}")
    return problems


HYPHEN_TOKENS = ("SBC-2026-A", "OCM-4.2-Installation-Guide", "2027-01-15")


def probe_hyphen_wrap(chromium: render.Chromium) -> list[str]:
    """(d) observe explicit-hyphen wrapping through the template M pipeline."""
    paras = []
    for token in HYPHEN_TOKENS:
        for k in range(0, 48):
            paras.append(f"<p>Wrap probe {'x' * k} {token} end.</p>")
    body = (f'<h1 id="sec-1">Hyphen Wrap Probe</h1>\n'
            f'<div style="width:60mm">\n' + "\n".join(paras) + "\n</div>\n")
    mdoc = render.MarkdownDoc(body, [render.Heading(1, "Hyphen Wrap Probe", "sec-1")], False)
    header, footer = render.header_footer("M", PROBE_META)
    pdf = chromium.pdf(render.build_pdf_html("M", PROBE_META, mdoc), header=header,
                       footer=footer, geometry=GEOMETRY["M"])
    path = PROBE_DIR / "probe-hyphen.pdf"
    path.write_bytes(pdf)
    raw = "\n".join(p.get_text() for p in pymupdf.open(path))
    norm = normalize_extracted(raw)
    problems: list[str] = []
    for token in HYPHEN_TOKENS:
        pieces = token.split("-")
        loose = r"\s*-\s*".join(re.escape(p) for p in pieces)
        splits: dict[str, int] = {}
        for m in re.finditer(loose, raw):
            seen = m.group(0)
            key = seen.replace("\n", " | ") if "\n" in seen else "intact"
            splits[key] = splits.get(key, 0) + 1
        restored = norm.count(token)
        print(f"  (d) {token!r}: {sum(splits.values())} occurrences extracted; line-split forms "
              f"{splits}; after normalization {restored}/48 read back as {token!r}")
        if restored != 48:
            problems.append(f"(d) {token}: only {restored}/48 occurrences survive normalization")
    return problems


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    PROBE_DIR.mkdir(parents=True, exist_ok=True)
    PROBE_MARKER.unlink(missing_ok=True)
    print(f"probe: playwright {importlib.metadata.version('playwright')}, "
          f"pymupdf {pymupdf.VersionBind}")
    expected = [(h.level, h.text) for h in render.render_markdown(PROBE_MARKDOWN).headings]
    problems: list[str] = []
    paths: dict[str, Path] = {}
    with render.Chromium() as chromium:
        for template in PDF_TEMPLATES:
            mdoc = render.pdf_markdown(PROBE_MARKDOWN, template)
            pdf = render.render_pdf(PROBE_META, mdoc, template, chromium)
            paths[template] = PROBE_DIR / f"probe-{template}.pdf"
            paths[template].write_bytes(pdf)
        for template in PDF_TEMPLATES:
            problems += probe_outline(template, paths[template], expected)
        for template in PDF_TEMPLATES:
            problems += probe_page_end_sweep(template, chromium)
        problems += probe_scan(paths["A"])
        problems += probe_columns(paths["B"])
        problems += probe_hyphen_wrap(chromium)
        for template in PDF_TEMPLATES:
            problems += probe_bands(template, paths[template], PROBE_META)
    if problems:
        print(f"probe: FAIL ({len(problems)} problem(s))")
        for p in problems:
            print(f"  - {p}")
        return 1
    PROBE_MARKER.write_text(tool_fingerprint() + "\n", encoding="utf-8")
    print(f"probe: PASS -> {PROBE_MARKER}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
