"""Field notes as RFC 5322 messages: the text/plain body is verbatim markdown
(headings intact), split by the same markdown heading splitter the corpus has
always used, fence toggle and pre-H1 synthetic section included. The Subject
header is never used; title and metadata come from the manifest.
"""
from __future__ import annotations

import email
import email.policy
from pathlib import Path

from ..parse import Document, number_sections, split_markdown
from .manifest import ManifestEntry, new_document


def extract_eml(entry: ManifestEntry, corpus_dir: Path) -> Document:
    path = corpus_dir / entry.file
    raw = path.read_bytes()
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    part = msg.get_body(preferencelist=("plain",))
    if part is None:
        raise ValueError(f"{path}: message has no text/plain body")
    body = part.get_content()
    doc = new_document(entry, corpus_dir, raw)
    doc.sections = number_sections(doc.document_id, split_markdown(body, doc.title))
    if not doc.sections:
        raise ValueError(f"{path}: document has no non-empty sections")
    return doc
