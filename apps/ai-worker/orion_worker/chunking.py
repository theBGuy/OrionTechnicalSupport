"""Three chunking strategies over the same canonical sections (spec §39).

Token counts are approximated as words x 1.3 — deterministic and offline. The
comparison between strategies is what matters, and all three use the same
approximation, so the ratio choice does not bias the experiment.

  fixed    : 500-token windows with 100-token overlap, blind to structure
  section  : one chunk per section; oversized sections split at paragraphs
  semantic : sections packed from atomic blocks (procedures, tables, warnings,
             fenced code, paragraphs) that are never split
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

from .parse import Document, Section

TOKEN_RATIO = 1.3
LIMIT_TOKENS = 500
OVERLAP_TOKENS = 100

STRATEGIES = ("fixed", "section", "semantic")


@dataclass
class Chunk:
    chunk_id: str
    document_id: str
    section_id: str | None
    header: str
    content: str
    token_count: int
    page_start: int | None = None  # None for unpaginated formats
    page_end: int | None = None


def _words(text: str) -> list[str]:
    return re.findall(r"\S+", text)


def token_count(text: str) -> int:
    return math.ceil(len(_words(text)) * TOKEN_RATIO)


def _mk(doc: Document, sec: Section | None, chunk_id: str, content: str,
        last: Section | None = None) -> Chunk:
    """`last` is the section owning the chunk's final word when it differs
    from `sec` (fixed windows span sections); pages run sec.start..last.end.
    A packed sub-chunk of an oversized section carries the whole section's
    range (accepted imprecision)."""
    heading = sec.heading if sec else doc.title
    end = last or sec
    return Chunk(
        chunk_id=chunk_id,
        document_id=doc.document_id,
        section_id=sec.section_id if sec else None,
        header=f"{doc.title} > {heading}",
        content=content,
        token_count=token_count(content),
        page_start=sec.page_start if sec else None,
        page_end=end.page_end if end else None,
    )


def chunk_fixed(doc: Document) -> list[Chunk]:
    window = int(LIMIT_TOKENS / TOKEN_RATIO)   # ~384 words
    step = window - int(OVERLAP_TOKENS / TOKEN_RATIO)
    # Flatten sections, remembering which section each word came from.
    words: list[str] = []
    owner: list[Section] = []
    for sec in doc.sections:
        for w in _words(sec.text):
            words.append(w)
            owner.append(sec)
    chunks: list[Chunk] = []
    i, n = 0, 1
    while i < len(words):
        piece = " ".join(words[i:i + window])
        last = owner[min(i + window, len(words)) - 1]
        chunks.append(_mk(doc, owner[i], f"{doc.document_id}#fixed#{n}", piece, last))
        if i + window >= len(words):
            break
        i += step
        n += 1
    return chunks


def _split_paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def _pack(doc: Document, sec: Section, units: list[str], joiner: str = "\n\n") -> list[Chunk]:
    """Greedily pack whole units into chunks of <= LIMIT_TOKENS. A single unit
    over the limit stays intact as an oversized chunk — never split a unit."""
    chunks: list[Chunk] = []
    cur: list[str] = []
    cur_tokens = 0
    n = 1

    def flush():
        nonlocal cur, cur_tokens, n
        if cur:
            chunks.append(_mk(doc, sec, f"{sec.section_id}#{n}", joiner.join(cur)))
            n += 1
            cur, cur_tokens = [], 0

    for u in units:
        t = token_count(u)
        if cur and cur_tokens + t > LIMIT_TOKENS:
            flush()
        cur.append(u)
        cur_tokens += t
    flush()
    return chunks


def chunk_section(doc: Document) -> list[Chunk]:
    chunks: list[Chunk] = []
    for sec in doc.sections:
        if token_count(sec.text) <= LIMIT_TOKENS:
            chunks.append(_mk(doc, sec, f"{sec.section_id}#1", sec.text))
        else:
            chunks.extend(_pack(doc, sec, _split_paragraphs(sec.text)))
    return chunks


_LIST_LINE = re.compile(r"^\s*(\d+[.)]|[-*+])\s")


def _blocks(text: str) -> list[str]:
    """Split section text into atomic blocks: fenced code, tables, blockquotes
    (warnings/notes), lists (procedures), and paragraphs."""
    lines = text.splitlines()
    blocks: list[str] = []
    cur: list[str] = []
    mode: str | None = None  # fence|table|quote|list|para

    def flush():
        nonlocal cur, mode
        if cur:
            blocks.append("\n".join(cur).strip())
        cur, mode = [], None

    for line in lines:
        stripped = line.strip()
        if mode == "fence":
            cur.append(line)
            if stripped.startswith("```"):
                flush()
            continue
        if stripped.startswith("```"):
            flush()
            mode = "fence"
            cur.append(line)
            continue
        if not stripped:
            if mode == "list":
                cur.append(line)  # blank lines inside a procedure stay with it
            else:
                flush()
            continue
        kind = ("table" if stripped.startswith("|")
                else "quote" if stripped.startswith(">")
                else "list" if _LIST_LINE.match(line)
                else "para")
        if kind == "para" and mode == "list" and line[:1] in (" ", "\t"):
            cur.append(line)  # indented continuation of a list item
            continue
        if mode != kind:
            flush()
            mode = kind
        cur.append(line)
    flush()
    return [b for b in blocks if b]


def chunk_semantic(doc: Document) -> list[Chunk]:
    chunks: list[Chunk] = []
    for sec in doc.sections:
        chunks.extend(_pack(doc, sec, _blocks(sec.text)))
    return chunks


CHUNKERS = {"fixed": chunk_fixed, "section": chunk_section, "semantic": chunk_semantic}


def chunk_document(doc: Document, strategy: str) -> list[Chunk]:
    return CHUNKERS[strategy](doc)
