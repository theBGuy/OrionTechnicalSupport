"""Born-digital PDFs (structure contract v2, pts 1-4 and 8).

Headings come ONLY from the embedded outline (get_toc), never from font size
or weight. Each page's text is clipped of the 15 mm header/footer bands,
tables are recovered by find_tables as pipe rows, and the remaining lines are
put in reading order (column-major between full-width separators on
two-column pages). Each outline entry is anchored at its heading line on the
destination page, and a section's body is the text between its heading
line(s) and the next entry's. Body text is taken only from pages >=
content_start_page; nothing above the first anchor is content. The only font
property read is monospace, to keep code blocks' line breaks.
"""
from __future__ import annotations

import bisect
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from ..parse import Document, RawSection, number_sections
from ..textnorm import normalize_extracted
from .layout import (FURNITURE_BAND_PT, Element, TableRows, TextLine, page_range,
                     reflow_cell, render)
from .manifest import ManifestEntry, new_document

log = logging.getLogger(__name__)

if hasattr(pymupdf, "no_recommend_layout"):
    pymupdf.no_recommend_layout()  # find_tables otherwise prints an ad to stdout

SEPARATOR_FRACTION = 0.60  # wider than this share of the content width = full-width
MARKER_MAX_PT = 6.0  # drawn list markers (Chromium paints bullets as small paths)
MARKER_GAP_PT = 14.0  # max distance from a marker's right edge to its line
# The outline destination lies between the heading's glyph top and baseline
# (template C: at the accent-bar box corner, up to 13 pt left of the text).
DEST_Y_TOLERANCE_PT = 6.0
DEST_X_RANGE_PT = (-5.0, 25.0)
# Text above the first heading on its page is masthead/letterhead furniture;
# the destination sits at most ~4 pt below the heading line's top.
ABOVE_FIRST_ANCHOR_PT = 5.0

_MONO_FONT = re.compile(r"mono|consolas|courier", re.IGNORECASE)


@dataclass
class _Item:
    """A unit of reading order: a block's lines, or a table."""
    x0: float
    y0: float
    x1: float
    y1: float
    lines: list[TextLine] = field(default_factory=list)
    table: TableRows | None = None

    @property
    def xmid(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def ymid(self) -> float:
        return (self.y0 + self.y1) / 2


def _bbox_item(lines: list[TextLine]) -> _Item:
    return _Item(min(l.x0 for l in lines), min(l.y0 for l in lines),
                 max(l.x1 for l in lines), max(l.y1 for l in lines), lines=lines)


def _inside(x: float, y: float, r: tuple[float, float, float, float]) -> bool:
    return r[0] <= x <= r[2] and r[1] <= y <= r[3]


def _page_items(page: pymupdf.Page, pno: int, block_base: int,
                drop_above: float | None) -> list[_Item]:
    """Positioned blocks and tables of one page, bands clipped, table text
    removed from the flow, list markers attached to their lines."""
    height = page.rect.height
    top, bottom = FURNITURE_BAND_PT, height - FURNITURE_BAND_PT

    def in_body(ymid: float) -> bool:
        return top < ymid < bottom and (drop_above is None or ymid >= drop_above)

    items: list[_Item] = []
    table_boxes: list[tuple[float, float, float, float]] = []
    for t in page.find_tables().tables:
        x0, y0, x1, y1 = t.bbox
        if not in_body((y0 + y1) / 2):
            continue
        table_boxes.append((x0, y0, x1, y1))
        rows = [[reflow_cell(c) for c in row] for row in t.extract()]
        rows = [r for r in rows if any(c for c in r)]
        items.append(_Item(x0, y0, x1, y1, table=TableRows(pno, x0, y0, x1, y1, rows)))

    markers = []
    for d in page.get_drawings():
        r = d["rect"]
        if 1.0 <= r.width <= MARKER_MAX_PT and 1.0 <= r.height <= MARKER_MAX_PT:
            markers.append(r)

    blocks = page.get_text("dict")["blocks"]
    for bno, b in enumerate(blocks):
        if b["type"] != 0:
            continue
        lines: list[TextLine] = []
        mono = True
        for ln in b["lines"]:
            x0, y0, x1, y1 = ln["bbox"]
            xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
            if not in_body(ym) or any(_inside(xm, ym, tb) for tb in table_boxes):
                continue
            spans = [s for s in ln["spans"] if s["text"]]
            text = "".join(s["text"] for s in spans)
            if not text.strip():
                continue
            mono = mono and all(
                (s["flags"] & 8) or _MONO_FONT.search(s["font"])
                for s in spans if s["text"].strip())
            bullet = any(
                m.x1 <= x0 + 0.5 and x0 - m.x1 <= MARKER_GAP_PT and y0 <= (m.y0 + m.y1) / 2 <= y1
                for m in markers)
            lines.append(TextLine(pno, x0, y0, x1, y1, text, block_base + bno, bullet=bullet))
        if lines:
            # An all-monospace block is preformatted: its line breaks are content.
            for tl in lines:
                tl.keep_lines = mono
            items.append(_bbox_item(lines))
    return items


def _split_columns(items: list[_Item], mid: float, wide: float) -> tuple[list, list, list]:
    """Assign items to full-width separators, left column or right column.
    A text block straddling the midline may be pymupdf merging lines across
    the gutter, so it is split and each line placed by its own midpoint."""
    seps: list[_Item] = []
    left: list[_Item] = []
    right: list[_Item] = []
    for it in items:
        if it.table is not None or not (it.x0 < mid < it.x1):
            if it.x1 - it.x0 > wide:
                seps.append(it)
            else:
                (left if it.xmid < mid else right).append(it)
            continue
        groups: list[tuple[str, list[TextLine]]] = []
        for ln in it.lines:
            kind = ("sep" if ln.x1 - ln.x0 > wide
                    else "left" if (ln.x0 + ln.x1) / 2 < mid else "right")
            if kind != "sep" and groups and groups[-1][0] == kind:
                groups[-1][1].append(ln)
            else:
                groups.append((kind, [ln]))
        for gi, (kind, lns) in enumerate(groups):
            for ln in lns:
                ln.block = ln.block * 100 + gi  # split parts reflow separately
            {"sep": seps, "left": left, "right": right}[kind].append(_bbox_item(lns))
    return seps, left, right


def _reading_order(items: list[_Item], two_column: bool, mid: float,
                   wide: float) -> list[_Item]:
    if not two_column:
        return sorted(items, key=lambda it: (round(it.y0, 1), it.x0))
    seps, left, right = _split_columns(items, mid, wide)
    seps.sort(key=lambda it: it.y0)
    sep_tops = [s.y0 for s in seps]
    bands: list[tuple[list[_Item], list[_Item]]] = [([], []) for _ in range(len(seps) + 1)]
    for col, members in ((0, left), (1, right)):
        for it in members:
            bands[bisect.bisect_right(sep_tops, it.ymid)][col].append(it)
    ordered: list[_Item] = []
    for k, (lcol, rcol) in enumerate(bands):
        lcol.sort(key=lambda it: it.y0)
        rcol.sort(key=lambda it: it.y0)
        if lcol and rcol and rcol[0].lines:
            rcol[0].lines[0].after_break = True  # column break inside this band
        ordered.extend(lcol)
        ordered.extend(rcol)
        if k < len(seps):
            ordered.append(seps[k])
    return ordered


def _is_two_column(pages: list[list[_Item]], mid: float, wide: float) -> bool:
    left = right = 0
    for items in pages:
        for it in items:
            if it.table is not None or it.x1 - it.x0 > wide:
                continue
            if it.x1 <= mid + 1:
                left += 1
            elif it.x0 >= mid - 1:
                right += 1
    return right >= 3 and right >= 0.25 * (left + right)


def _flatten(ordered: list[_Item]) -> list[Element]:
    out: list[Element] = []
    for it in ordered:
        if it.table is not None:
            out.append(it.table)
        else:
            out.extend(it.lines)
    return out


def _heading_span(stream: list[Element], start: int, page: int,
                  target: str) -> int | None:
    """End index (exclusive) if the lines from `start` spell the heading:
    one line equal to it, or soft-wrapped lines whose join equals it."""
    acc = ""
    j = start
    while j < len(stream):
        el = stream[j]
        if not isinstance(el, TextLine) or el.page != page:
            return None
        acc = f"{acc} {el.text}" if acc else el.text
        got = normalize_extracted(acc)
        j += 1
        if got == target:
            return j
        if not got or not target.startswith(got):
            return None
    return None


def _locate_anchors(path: Path, toc: list, stream: list[Element],
                    first_page: int) -> list[tuple[int, int]]:
    """(start, end) stream indices of each outline entry's heading line(s),
    searched in reading order after the previous anchor."""
    anchors: list[tuple[int, int]] = []
    cursor = 0
    for _level, title, page, dest in toc:
        if page < first_page:
            anchors.append((cursor, cursor))  # heading before the body pages: no body of its own
            continue
        target = normalize_extracted(title)
        point = dest.get("to")
        textual: list[tuple[int, int]] = []
        geometric: list[tuple[int, int]] = []
        for i in range(cursor, len(stream)):
            el = stream[i]
            if not isinstance(el, TextLine):
                continue
            if el.page > page:
                break
            if el.page < page:
                continue
            end = _heading_span(stream, i, page, target)
            if end is None:
                continue
            textual.append((i, end))
            if point is not None:
                y, x = point.y, point.x
                dy = 0.0 if el.y0 - 1 <= y <= el.y1 + 1 else min(abs(y - el.y0), abs(y - el.y1))
                if dy <= DEST_Y_TOLERANCE_PT and DEST_X_RANGE_PT[0] <= el.x0 - x <= DEST_X_RANGE_PT[1]:
                    geometric.append((i, end))
                    break
        if geometric:
            found = geometric[0]
        elif textual:
            found = textual[0]
            log.warning("%s: outline entry %r anchored by text only (page %d)", path, title, page)
        else:
            raise ValueError(f"{path}: outline entry {title!r} not found on page {page} "
                             "after the previous heading")
        anchors.append(found)
        cursor = found[1]
    return anchors


def extract_pdf(entry: ManifestEntry, corpus_dir: Path) -> Document:
    path = corpus_dir / entry.file
    raw = path.read_bytes()
    with pymupdf.open(stream=raw, filetype="pdf") as pdf:
        toc = pdf.get_toc(simple=False)
        if not toc:
            raise ValueError(f"{path}: no document outline; PDF headings come only from it")
        if any(t[2] < 1 for t in toc):
            raise ValueError(f"{path}: outline entry without a destination page")
        first = entry.content_start_page
        if first > pdf.page_count:
            raise ValueError(f"{path}: content_start_page {first} > page count {pdf.page_count}")
        first_dest = toc[0][3].get("to")

        pages: list[list[_Item]] = []
        widths: list[float] = []
        for pno in range(first, pdf.page_count + 1):
            page = pdf[pno - 1]
            drop_above = None
            if pno == toc[0][2] and first_dest is not None:
                drop_above = first_dest.y - ABOVE_FIRST_ANCHOR_PT
            pages.append(_page_items(page, pno, pno * 100_000, drop_above))
            widths.append(page.rect.width)

    spans = [it for items in pages for it in items]
    if not spans:
        raise ValueError(f"{path}: no text on pages >= {first}")
    content_width = max(it.x1 for it in spans) - min(it.x0 for it in spans)
    wide = SEPARATOR_FRACTION * content_width
    mid = widths[0] / 2
    two_column = _is_two_column(pages, mid, wide)

    stream: list[Element] = []
    for items, width in zip(pages, widths):
        ordered = _reading_order(items, two_column, width / 2, wide)
        page_elems = _flatten(ordered)
        if page_elems and isinstance(page_elems[0], TextLine) and stream:
            page_elems[0].after_break = True  # page break
        stream.extend(page_elems)

    anchors = _locate_anchors(path, toc, stream, first)
    if anchors[0][0] > 0:
        log.warning("%s: dropped %d elements above the first outline anchor", path, anchors[0][0])

    raw_sections: list[RawSection] = []
    for k, (level, title, _page, _dest) in enumerate(toc):
        body = stream[anchors[k][1]:anchors[k + 1][0]] if k + 1 < len(toc) else stream[anchors[k][1]:]
        p0, p1 = page_range(body)
        raw_sections.append(RawSection(title, level, render(body), p0, p1))

    doc = new_document(entry, corpus_dir, raw)
    doc.sections = number_sections(doc.document_id, raw_sections)
    if not doc.sections:
        raise ValueError(f"{path}: document has no non-empty sections")
    return doc
