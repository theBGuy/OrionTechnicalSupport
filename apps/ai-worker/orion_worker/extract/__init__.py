"""Per-format extraction of the rendered corpus into the canonical document
model. The manifest's `format` field alone picks the extractor (never the file
extension or folder), and the manifest alone supplies policy metadata.

Public seams (the extraction fidelity gate re-extracts through these):
    load_manifest(corpus_dir) -> list[ManifestEntry]
    extract_document(entry, corpus_dir) -> Document
    extract_corpus(corpus_dir) -> list[Document]
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from ..parse import Document
from .eml import extract_eml
from .html import extract_html
from .manifest import ManifestEntry, load_manifest
from .pdf import extract_pdf
from .scanned import extract_scanned
from .yamldoc import extract_yaml

__all__ = ["ManifestEntry", "load_manifest", "extract_document", "extract_corpus"]

_EXTRACTORS: dict[str, Callable[[ManifestEntry, Path], Document]] = {
    "pdf": extract_pdf,
    "pdf_scanned": extract_scanned,
    "html": extract_html,
    "eml": extract_eml,
    "yaml": extract_yaml,
}


def extract_document(entry: ManifestEntry, corpus_dir: Path) -> Document:
    return _EXTRACTORS[entry.format](entry, corpus_dir)


def extract_corpus(corpus_dir: Path) -> list[Document]:
    return [extract_document(e, corpus_dir) for e in load_manifest(corpus_dir)]
