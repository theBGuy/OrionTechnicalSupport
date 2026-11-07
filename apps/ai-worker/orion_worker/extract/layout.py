"""Text reconstruction shared by the paginated extractors (born-digital and
scanned PDF): positioned lines in reading order become paragraphs, list items
and pipe-row tables.

Wrapped lines are re-joined so identifiers survive in STORED content: the API's
identifier arm matches artifact ids with a literal LIKE over chunk content,
and a line break inside "GX500-4.2-Troubleshooting-Guide" would hide it.
Chromium only breaks lines after an existing hyphen, so a line ending in
letter+hyphen continues the same word on the next line.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

FURNITURE_BAND_PT = 15 * 72 / 25.4  # header/footer band height (contract pt 2)
# Vertical whitespace below a line, as a share of its height, still read as
# line spacing; measured paragraph gaps in every template are well above it.
PARAGRAPH_LEADING = 0.45

_NUMBERED = re.compile(r"^\d+[.)]\s")
_GLYPH_BULLET = re.compile("^[\u2022\u00b7\u25cf\u25aa\u25e6\u2023\u2043\u2219]\\s*")
_WORD_HYPHEN = re.compile(r"[^\W_]-$")
_SENTENCE_END = re.compile(r"[.:;!?)\]\"'|]$")


@dataclass
class TextLine:
    page: int  # 1-based
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    block: int  # lines sharing a block id reflow into one paragraph
    bullet: bool = False      # a drawn list marker sits just left of the line
    keep_lines: bool = False  # preformatted block: its line breaks are content
    after_break: bool = False  # first line after a column or page break


@dataclass
class TableRows:
    page: int
    x0: float
    y0: float
    x1: float
    y1: float
    rows: list[list[str]] = field(default_factory=list)


Element = TextLine | TableRows


def join_wrapped(prev: str, nxt: str) -> str:
    """Join a wrapped line onto the text before it."""
    prev = prev.rstrip()
    nxt = nxt.lstrip()
    if prev.endswith("\u00ad"):
        return prev[:-1] + nxt
    if _WORD_HYPHEN.search(prev) and nxt[:1].isalnum():
        return prev + nxt
    if not prev:
        return nxt
    return prev + " " + nxt


def reflow_cell(text: str | None) -> str:
    if not text:
        return ""
    out = ""
    for line in text.splitlines():
        if line.strip():
            out = join_wrapped(out, line) if out else line.strip()
    return out


def _starts_item(line: TextLine) -> bool:
    return line.bullet or bool(_GLYPH_BULLET.match(line.text.lstrip()))


def _item_text(line: TextLine) -> str:
    text = line.text.strip()
    if line.bullet:
        return "- " + text
    m = _GLYPH_BULLET.match(text)
    if m:
        return "- " + text[m.end():]
    return text


def _paragraph(lines: list[TextLine]) -> list[str]:
    """Logical lines of one block: wraps joined, list items kept apart."""
    out: list[str] = []
    item_x0: float | None = None  # x of the current numbered item's marker
    prev: TextLine | None = None
    for line in lines:
        text = line.text.strip()
        if not text:
            continue
        numbered = bool(_NUMBERED.match(text))
        new = (
            prev is None
            or line.keep_lines
            or _starts_item(line)
            or (numbered and (
                (item_x0 is not None and line.x0 <= item_x0 + 2)
                or line.x0 < prev.x0 - 2))
        )
        if new:
            out.append(_item_text(line))
            item_x0 = line.x0 if (numbered or _starts_item(line)) else None
        else:
            out[-1] = join_wrapped(out[-1], text)
        prev = line
    return out


def _continues(prev: TextLine, nxt: TextLine) -> bool:
    """pymupdf sometimes splits one paragraph into several blocks. A block
    starting within normal line spacing below the previous line, at its left
    edge or a hanging indent, and not as a new list item, continues it."""
    if (nxt.page != prev.page or nxt.after_break or nxt.keep_lines or prev.keep_lines
            or _starts_item(nxt) or _NUMBERED.match(nxt.text.strip())):
        return False
    gap = nxt.y0 - prev.y1
    indent = nxt.x0 - prev.x0
    return -1.0 <= gap < PARAGRAPH_LEADING * (prev.y1 - prev.y0) and -2.0 <= indent <= 12.0


def _table_block(tables: list[TableRows]) -> list[str]:
    rows: list[list[str]] = []
    for t in tables:
        body = t.rows
        # A table continued on the next page repeats its header row (thead).
        if rows and body and body[0] == rows[0]:
            body = body[1:]
        rows.extend(body)
    return ["| " + " | ".join(r) + " |" for r in rows]


def render(elements: list[Element]) -> str:
    """Section body text from elements in reading order."""
    paragraphs: list[list[str]] = []
    i = 0
    while i < len(elements):
        el = elements[i]
        if isinstance(el, TableRows):
            group = [el]
            i += 1
            while (i < len(elements) and isinstance(elements[i], TableRows)
                   and elements[i].rows and group[0].rows
                   and len(elements[i].rows[0]) == len(group[0].rows[0])
                   and elements[i].rows[0] == group[0].rows[0]):
                group.append(elements[i])
                i += 1
            rows = _table_block(group)
            if rows:
                paragraphs.append(rows)
            continue
        block_lines = [el]
        i += 1
        while (i < len(elements) and isinstance(elements[i], TextLine)
               and (elements[i].block == block_lines[-1].block
                    or _continues(block_lines[-1], elements[i]))):
            block_lines.append(elements[i])
            i += 1
        logical = _paragraph(block_lines)
        if not logical:
            continue
        first = block_lines[0]
        prev_par = paragraphs[-1] if paragraphs else None
        if (prev_par and first.after_break and not first.keep_lines
                and not _starts_item(first) and not _NUMBERED.match(first.text.strip())
                and not prev_par[-1].startswith("|")):
            # A paragraph continued across a column or page break.
            tail = prev_par[-1]
            head = logical[0]
            if _WORD_HYPHEN.search(tail) and head[:1].isalnum():
                prev_par[-1] = tail + head
                prev_par.extend(logical[1:])
                continue
            if not _SENTENCE_END.search(tail) and head[:1].islower():
                prev_par[-1] = tail + " " + head
                prev_par.extend(logical[1:])
                continue
        paragraphs.append(logical)
    return "\n\n".join("\n".join(p) for p in paragraphs)


def page_range(elements: list[Element]) -> tuple[int | None, int | None]:
    pages = [el.page for el in elements]
    return (min(pages), max(pages)) if pages else (None, None)
