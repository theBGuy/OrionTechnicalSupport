"""Corpus parsing: Markdown-with-front-matter and metadata-headed YAML files
into the canonical document/section model (docs/architecture.md).

Parsing is strict: a corpus file missing required metadata raises, because a
silently skipped document would surface later as a mystery retrieval failure.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

REQUIRED_FIELDS = (
    "document_id", "title", "document_type", "status", "authority_level", "site_scope",
)


@dataclass
class Section:
    section_id: str
    heading: str
    level: int
    position: int
    text: str  # body text of the section, heading line excluded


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
    sections: list[Section] = field(default_factory=list)


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "section"


def _meta_to_doc(meta: dict, path: Path, raw: bytes) -> Document:
    missing = [f for f in REQUIRED_FIELDS if meta.get(f) in (None, "")]
    if missing:
        raise ValueError(f"{path}: missing front-matter fields: {missing}")
    eff = meta.get("effective_date")
    return Document(
        document_id=str(meta["document_id"]),
        title=str(meta["title"]),
        document_type=str(meta["document_type"]),
        product=(str(meta["product"]) if meta.get("product") not in (None, "") else None),
        applicable_versions=[str(v) for v in (meta.get("applicable_versions") or [])],
        revision=(str(meta["revision"]) if meta.get("revision") is not None else None),
        effective_date=(str(eff) if eff is not None else None),
        status=str(meta["status"]),
        supersedes=[str(s) for s in (meta.get("supersedes") or [])],
        superseded_by=(str(meta["superseded_by"]) if meta.get("superseded_by") else None),
        authority_level=int(meta["authority_level"]),
        site_scope=str(meta["site_scope"]),
        source_path=path.as_posix(),
        source_sha256=hashlib.sha256(raw).hexdigest(),
    )


_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def parse_markdown(path: Path) -> Document:
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    m = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not m:
        raise ValueError(f"{path}: no YAML front-matter block")
    meta = yaml.safe_load(m.group(1))
    doc = _meta_to_doc(meta, path, raw)

    body = text[m.end():]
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
    if any(l.strip() for l in pre):
        sections.insert(0, (doc.title, 1, pre))

    used: dict[str, int] = {}
    for pos, (heading, level, lines) in enumerate(sections):
        slug = _slug(heading)
        used[slug] = used.get(slug, 0) + 1
        if used[slug] > 1:
            slug = f"{slug}-{used[slug]}"
        body_text = "\n".join(lines).strip()
        if not body_text:
            continue  # pure container headings carry no retrievable content
        doc.sections.append(Section(
            section_id=f"{doc.document_id}#{slug}",
            heading=heading, level=level, position=pos, text=body_text,
        ))
    if not doc.sections:
        raise ValueError(f"{path}: document has no non-empty sections")
    return doc


def parse_yaml_doc(path: Path) -> Document:
    raw = path.read_bytes()
    data = yaml.safe_load(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a mapping at top level")
    payload = data.pop("data", None)
    doc = _meta_to_doc(data, path, raw)
    if payload is None:
        raise ValueError(f"{path}: YAML corpus document has no 'data' payload")
    content = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True).strip()
    doc.sections.append(Section(
        section_id=f"{doc.document_id}#data",
        heading=doc.title, level=1, position=0, text=content,
    ))
    return doc


def parse_corpus(corpus_dir: Path) -> list[Document]:
    docs: list[Document] = []
    for path in sorted(corpus_dir.rglob("*")):
        if path.suffix == ".md":
            docs.append(parse_markdown(path))
        elif path.suffix in (".yaml", ".yml"):
            docs.append(parse_yaml_doc(path))
    ids = [d.document_id for d in docs]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"duplicate document_ids in corpus: {sorted(dupes)}")
    return docs
