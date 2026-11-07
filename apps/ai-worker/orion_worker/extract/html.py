"""HTML release notes and site wiki pages (stdlib html.parser).

Only <main> is document content (structure contract v2, pt 5): head, title,
script, style, header, nav and footer are furniture and dropped. h1..h6 are
headings with level = tag digit; tables become pipe rows with leading and
trailing pipes (chunking detects table blocks by the leading pipe); list items
become "- " / "N. " lines; block elements are separated by blank lines. Text
inside <main> before the first heading becomes the synthetic pre-H1 section
(OCM-4.2.5's revision banner).
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

from ..parse import Document, RawSection, number_sections
from .manifest import ManifestEntry, new_document

_SKIP = {"head", "title", "script", "style", "header", "nav", "footer", "template", "noscript"}
_HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
_BLOCKS = {
    "p", "div", "blockquote", "section", "article", "aside", "figure", "figcaption",
    "dl", "dt", "dd", "details", "summary", "address", "caption",
}
_WS = re.compile(r"\s+")


def _collapse(parts: list[str]) -> str:
    return _WS.sub(" ", "".join(parts)).strip()


class _MainContent(HTMLParser):
    """Collects ("heading", level, text) and ("block", text) items from <main>."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.main = 0
        self.skip = 0
        self.items: list[tuple] = []
        self.lines: list[str] = []      # finished lines of the current block
        self.cur: list[str] = []        # fragments of the current line
        self.prefix = ""                # list marker for the next flushed line
        self.lists: list[list] = []     # stack of [tag, next ordinal]
        self.heading: tuple[int, list[str]] | None = None
        self.table: list[list[str]] | None = None
        self.row: list[str] | None = None
        self.cell: list[str] | None = None
        self.pre: list[str] | None = None

    # -- buffer management -------------------------------------------------
    def _flush_line(self) -> None:
        text = _collapse(self.cur)
        self.cur = []
        if text:
            self.lines.append(self.prefix + text)
            if self.lists:
                # Further lines of the same item are indented continuations.
                self.prefix = "  " * len(self.lists)
            else:
                self.prefix = ""

    def _flush_block(self) -> None:
        self._flush_line()
        if self.lines:
            self.items.append(("block", "\n".join(self.lines)))
        self.lines = []
        self.prefix = ""

    # -- parser callbacks ----------------------------------------------------
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "main":
            self.main += 1
            return
        if not self.main:
            return
        if tag in _SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in _HEADINGS:
            self._flush_block()
            self.heading = (_HEADINGS[tag], [])
        elif tag == "table":
            self._flush_block()
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []
        elif tag == "br":
            if self.cell is not None:
                self.cell.append(" ")
            elif self.pre is not None:
                self.pre.append("\n")
            else:
                self._flush_line()
        elif tag == "hr":
            self._flush_block()
        elif tag == "pre":
            if self.lists:
                self._flush_line()
            else:
                self._flush_block()
            self.pre = []
        elif tag in ("ul", "ol"):
            if self.lists:
                self._flush_line()
            else:
                self._flush_block()
            start = dict(attrs).get("start")
            self.lists.append([tag, int(start) if start and start.isdigit() else 1])
        elif tag == "li" and self.lists:
            self._flush_line()
            kind = self.lists[-1]
            indent = "  " * (len(self.lists) - 1)
            if kind[0] == "ol":
                self.prefix = f"{indent}{kind[1]}. "
                kind[1] += 1
            else:
                self.prefix = f"{indent}- "
        elif tag in _BLOCKS:
            if self.lists:
                self._flush_line()
            else:
                self._flush_block()

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag == "main":
            if self.main:
                self._flush_block()
                self.main -= 1
            return
        if not self.main:
            return
        if tag in _SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag in _HEADINGS and self.heading is not None:
            level, parts = self.heading
            self.items.append(("heading", level, _collapse(parts)))
            self.heading = None
        elif tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append(_collapse(self.cell))
            self.cell = None
        elif tag == "tr" and self.row is not None and self.table is not None:
            if self.row:
                self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            rows = ["| " + " | ".join(r) + " |" for r in self.table]
            if rows:
                self.items.append(("block", "\n".join(rows)))
            self.table = None
        elif tag == "pre" and self.pre is not None:
            text = "".join(self.pre)
            self.pre = None
            if text.startswith("\n"):
                text = text[1:]  # the HTML parser keeps the newline after <pre>
            for line in text.rstrip().split("\n"):
                self.lines.append(self.prefix + line.rstrip() if self.prefix else line.rstrip())
            if self.lists:
                self.prefix = "  " * len(self.lists)
            else:
                self._flush_block()
        elif tag in ("ul", "ol") and self.lists:
            self._flush_line()
            self.lists.pop()
            if not self.lists:
                self._flush_block()
            else:
                self.prefix = "  " * len(self.lists)
        elif tag == "li":
            self._flush_line()
        elif tag in _BLOCKS:
            if self.lists:
                self._flush_line()
            else:
                self._flush_block()

    def handle_data(self, data: str) -> None:
        if not self.main or self.skip:
            return
        if self.heading is not None:
            self.heading[1].append(data)
        elif self.cell is not None:
            self.cell.append(data)
        elif self.table is not None:
            return  # inter-cell whitespace
        elif self.pre is not None:
            self.pre.append(data)
        else:
            self.cur.append(data)


def extract_html(entry: ManifestEntry, corpus_dir: Path) -> Document:
    path = corpus_dir / entry.file
    raw = path.read_bytes()
    parser = _MainContent()
    parser.feed(raw.decode("utf-8"))
    parser.close()
    if parser.main or not parser.items:
        raise ValueError(f"{path}: no closed <main> content")

    raw_sections: list[RawSection] = []
    pre: list[str] = []
    current: tuple[str, int, list[str]] | None = None
    for item in parser.items:
        if item[0] == "heading":
            if current:
                raw_sections.append(RawSection(current[0], current[1], "\n\n".join(current[2])))
            current = (item[2], item[1], [])
        elif current:
            current[2].append(item[1])
        else:
            pre.append(item[1])
    if current:
        raw_sections.append(RawSection(current[0], current[1], "\n\n".join(current[2])))
    if any(p.strip() for p in pre):
        raw_sections.insert(0, RawSection(entry.title, 1, "\n\n".join(pre)))

    doc = new_document(entry, corpus_dir, raw)
    doc.sections = number_sections(doc.document_id, raw_sections)
    if not doc.sections:
        raise ValueError(f"{path}: document has no non-empty sections")
    return doc
