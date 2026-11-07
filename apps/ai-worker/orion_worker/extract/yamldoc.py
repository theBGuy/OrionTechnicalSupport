"""YAML site documents: the payload under `data:` becomes one section.

Content is a deterministic yaml.safe_dump of the payload with NO
normalization: apps/api evidence selection hard-codes the
`SITE-<site>-SOFTWARE-BASELINE#data#1` chunk, and the stored text must stay
byte-identical to the markdown-era ingest.
"""
from __future__ import annotations

from pathlib import Path

import yaml

from ..parse import Document, Section
from .manifest import ManifestEntry, new_document


def extract_yaml(entry: ManifestEntry, corpus_dir: Path) -> Document:
    path = corpus_dir / entry.file
    raw = path.read_bytes()
    data = yaml.safe_load(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a mapping at top level")
    payload = data.pop("data", None)
    if payload is None:
        raise ValueError(f"{path}: YAML corpus document has no 'data' payload")
    # Metadata comes from the manifest; a mismatched id means the manifest
    # points at the wrong file.
    if "document_id" in data and str(data["document_id"]) != entry.document_id:
        raise ValueError(
            f"{path}: document_id {data['document_id']!r} != manifest {entry.document_id!r}")
    doc = new_document(entry, corpus_dir, raw)
    content = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True).strip()
    doc.sections.append(Section(
        section_id=f"{doc.document_id}#data",
        heading=doc.title, level=1, position=0, text=content,
    ))
    return doc
