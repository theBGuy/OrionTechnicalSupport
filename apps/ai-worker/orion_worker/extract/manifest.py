"""corpus/rendered/manifest.yaml: the DMS-export stand-in that carries every
document's policy metadata and format.

Validation is strict (parse.py philosophy): a document the manifest gets
wrong would otherwise surface later as a mystery retrieval failure, so every
inconsistency between the manifest and the files on disk raises.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import yaml

from ..parse import Document

MANIFEST_NAME = "manifest.yaml"
FORMATS = ("pdf", "pdf_scanned", "html", "eml", "yaml")

ENTRY_KEYS = (
    "document_id", "file", "format", "title", "document_type", "product",
    "applicable_versions", "revision", "effective_date", "status", "supersedes",
    "superseded_by", "authority_level", "site_scope", "content_start_page",
)
_NULLABLE = {"product", "revision", "effective_date", "superseded_by"}
_LISTS = {"applicable_versions", "supersedes"}


@dataclass(frozen=True)
class ManifestEntry:
    document_id: str
    file: str  # posix path relative to the corpus dir
    format: str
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
    content_start_page: int


def _entry(raw: object, where: str) -> ManifestEntry:
    if not isinstance(raw, dict):
        raise ValueError(f"{where}: manifest entry is not a mapping")
    missing = [k for k in ENTRY_KEYS if k not in raw]
    if missing:
        raise ValueError(f"{where}: manifest entry missing keys {missing}")
    for k in ENTRY_KEYS:
        v = raw[k]
        if k in _LISTS:
            # A bare YAML float (4.10 -> 4.1) would silently corrupt a version.
            if not isinstance(v, list) or not all(isinstance(s, str) for s in v):
                raise ValueError(f"{where}: {k} must be a list of strings, got {v!r}")
        elif v is None and k not in _NULLABLE:
            raise ValueError(f"{where}: {k} must not be null")
    if raw["format"] not in FORMATS:
        raise ValueError(f"{where}: invalid format {raw['format']!r} (valid: {FORMATS})")
    csp = raw["content_start_page"]
    if isinstance(csp, bool) or not isinstance(csp, int) or csp < 1:
        raise ValueError(f"{where}: content_start_page must be an int >= 1, got {csp!r}")
    auth = raw["authority_level"]
    if isinstance(auth, bool) or not isinstance(auth, int):
        raise ValueError(f"{where}: authority_level must be an int, got {auth!r}")

    def opt(k: str) -> str | None:
        v = raw[k]
        return None if v in (None, "") else str(v)

    return ManifestEntry(
        document_id=str(raw["document_id"]),
        file=str(raw["file"]),
        format=str(raw["format"]),
        title=str(raw["title"]),
        document_type=str(raw["document_type"]),
        product=opt("product"),
        applicable_versions=list(raw["applicable_versions"]),
        revision=opt("revision"),
        effective_date=opt("effective_date"),
        status=str(raw["status"]),
        supersedes=list(raw["supersedes"]),
        superseded_by=opt("superseded_by"),
        authority_level=auth,
        site_scope=str(raw["site_scope"]),
        content_start_page=csp,
    )


def load_manifest(corpus_dir: Path) -> list[ManifestEntry]:
    """Parse and validate the manifest against the files on disk."""
    manifest_path = corpus_dir / MANIFEST_NAME
    if not manifest_path.is_file():
        raise FileNotFoundError(
            f"{corpus_dir}: no {MANIFEST_NAME}. Ingest reads only the rendered corpus "
            f"(corpus/rendered); markdown sources are not an ingest input.")
    data = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("documents"), list):
        raise ValueError(f"{manifest_path}: expected a top-level 'documents:' list")

    entries: list[ManifestEntry] = []
    seen_ids: set[str] = set()
    seen_files: set[str] = set()
    for i, raw in enumerate(data["documents"]):
        where = f"{manifest_path} documents[{i}]"
        e = _entry(raw, where)
        if e.document_id in seen_ids:
            raise ValueError(f"{where}: duplicate document_id {e.document_id}")
        if e.file in seen_files:
            raise ValueError(f"{where}: file {e.file} listed twice")
        path = corpus_dir / e.file
        if not path.resolve().is_relative_to(corpus_dir.resolve()):
            raise ValueError(f"{where}: file {e.file} escapes the corpus dir")
        if not path.is_file():
            raise FileNotFoundError(f"{where}: {e.document_id} file not on disk: {path}")
        seen_ids.add(e.document_id)
        seen_files.add(e.file)
        entries.append(e)

    # Anything on disk the manifest does not list would be silently ignored;
    # only the manifest itself and dotfiles (.gitattributes) are exempt.
    for path in sorted(corpus_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(corpus_dir).as_posix()
        if rel == MANIFEST_NAME or any(part.startswith(".") for part in Path(rel).parts):
            continue
        if rel not in seen_files:
            raise ValueError(f"{path}: file under the corpus dir is not listed in {MANIFEST_NAME}")
    return entries


def new_document(entry: ManifestEntry, corpus_dir: Path, raw: bytes) -> Document:
    """A Document carrying the manifest's metadata for the rendered file."""
    return Document(
        document_id=entry.document_id,
        title=entry.title,
        document_type=entry.document_type,
        product=entry.product,
        applicable_versions=list(entry.applicable_versions),
        revision=entry.revision,
        effective_date=entry.effective_date,
        status=entry.status,
        supersedes=list(entry.supersedes),
        superseded_by=entry.superseded_by,
        authority_level=entry.authority_level,
        site_scope=entry.site_scope,
        source_path=(corpus_dir / entry.file).as_posix(),
        source_sha256=hashlib.sha256(raw).hexdigest(),
        source_format=entry.format,
        source_file=entry.file,
    )
