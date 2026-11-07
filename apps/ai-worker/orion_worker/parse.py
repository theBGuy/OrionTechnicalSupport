"""The canonical document/section model (docs/architecture.md) and the shared
section-numbering rules every extractor feeds into.

Section ids are a cross-package contract (the Go API, the eval sets and the
fidelity gate all address them), so the slug, duplicate-suffix, empty-skip and
position rules live here once. Format-specific extraction lives in
orion_worker.extract.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .textnorm import clean_extracted


@dataclass
class Section:
    section_id: str
    heading: str
    level: int
    position: int
    text: str  # body text of the section, heading line excluded
    page_start: int | None = None  # 1-based; None for unpaginated formats
    page_end: int | None = None


@dataclass
class Document:
    document_id: str
    title: str
    document_type: str
    product: str | None
    applicable_versions: list[str]
    revision: str | None
    effective_date: str | None
    status: str
    supersedes: list[str]
    superseded_by: str | None
    authority_level: int
    site_scope: str
    source_path: str
    source_sha256: str
    source_format: str
    source_file: str  # manifest `file` value, posix, relative to the corpus dir
    sections: list[Section] = field(default_factory=list)


@dataclass
class RawSection:
    """A heading and its body as an extractor recovered it, before numbering."""
    heading: str
    level: int
    text: str
    page_start: int | None = None
    page_end: int | None = None


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "section"


def number_sections(document_id: str, raw: list[RawSection]) -> list[Section]:
    """Assign section ids and positions. Duplicate slugs get -N suffixes in
    document order, and a section whose cleaned body is empty is skipped but
    still consumes its slug count and position, so ids and positions match the
    markdown ingest exactly."""
    sections: list[Section] = []
    used: dict[str, int] = {}
    for pos, rs in enumerate(raw):
        slug = _slug(rs.heading)
        used[slug] = used.get(slug, 0) + 1
        if used[slug] > 1:
            slug = f"{slug}-{used[slug]}"
        body_text = clean_extracted(rs.text).strip()
        if not body_text:
            continue  # pure container headings carry no retrievable content
        sections.append(Section(
            section_id=f"{document_id}#{slug}",
            heading=rs.heading, level=rs.level, position=pos, text=body_text,
            page_start=rs.page_start, page_end=rs.page_end,
        ))
    return sections


_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def split_markdown(body: str, title: str) -> list[RawSection]:
    """Split a markdown body at ATX headings. Lines inside ``` fences never
    count as headings, and text before the first heading becomes a synthetic
    section headed by the document title."""
    sections: list[tuple[str, int, list[str]]] = []  # (heading, level, lines)
    current: tuple[str, int, list[str]] | None = None
    in_fence = False
    pre: list[str] = []
    for line in body.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        h = None if in_fence else _HEADING.match(line)
        if h:
            if current:
                sections.append(current)
            current = (h.group(2), len(h.group(1)), [])
        elif current:
            current[2].append(line)
        else:
            pre.append(line)
    if current:
        sections.append(current)
    if any(line.strip() for line in pre):
        sections.insert(0, (title, 1, pre))
    return [RawSection(heading=h, level=lvl, text="\n".join(lines)) for h, lvl, lines in sections]
