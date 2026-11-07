"""Advisory spot-fact gate over corpus/rendered: each needle must appear in the
normalized extracted text of its rendered artifact (extract_text.extract:
PDF bands clipped and pages before content_start_page skipped, HTML <main>
only, .eml body). Exits nonzero listing every missing fact.

Normalization is extract_text.normalize_extracted, an ADVISORY copy of
structure contract v2 section 7; the owner is
orion_worker.textnorm.normalize_extracted and the authoritative fidelity gate
(eval package) imports that function, not this one.

Each needle is also checked against its corpus/raw source first, and the
table-only cross-references must occur in that source only on `|` table rows,
so a pass here proves the table cells survived rendering.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import RAW_DIR, RENDERED_DIR  # noqa: E402
from extract_text import extract, normalize_extracted  # noqa: E402


@dataclass(frozen=True)
class Fact:
    needle: str
    artifact: str  # path relative to corpus/rendered
    source: str  # path relative to corpus/raw
    origin: str  # where the fact is pinned
    table_only: bool = False


FACTS = (
    Fact("Upgrade OCM to 4.2.4", "tsb/TSB-2026-014.pdf", "tsb/TSB-2026-014.md",
         "tsbs.yaml TSB-2026-014.key_facts (raw L48)"),
    Fact("60 seconds", "tsb/TSB-2026-014.pdf", "tsb/TSB-2026-014.md",
         "tsbs.yaml TSB-2026-014.key_facts (raw L59)"),
    Fact("2027-03-01", "tsb/TSB-2026-002.pdf", "tsb/TSB-2026-002.md",
         "tsbs.yaml TSB-2026-002.key_facts (raw L18, template M)"),
    Fact("SBC-2026-A", "pcn/PCN-2026-007.pdf", "pcn/PCN-2026-007.md",
         "pcns.yaml PCN-2026-007.facts (raw L19, template L)"),
    Fact("TLS 1.3", "release-notes/GX500-4.1-Release-Notes.html",
         "release-notes/GX500-4.1-Release-Notes.md",
         "documents.yaml GX500-4.1-Release-Notes.unique_facts (raw L19)"),
    Fact("20 seconds", "release-notes/OCM-4.2.5-Release-Notes.html",
         "release-notes/OCM-4.2.5-Release-Notes.md",
         "documents.yaml OCM-4.2.5-Release-Notes.unique_facts (raw L29)"),
    Fact("5481", "manuals/GX500-4.2-Troubleshooting-Guide.pdf",
         "manuals/GX500-4.2-Troubleshooting-Guide.md",
         "GX500-4.2-Troubleshooting-Guide (raw L70 table + L234/L272 prose)"),
    Fact("OCM-4.2-Installation-Guide", "manuals/OMC-4.2-Administration-Guide.pdf",
         "manuals/OMC-4.2-Administration-Guide.md",
         "cross-reference (raw L35, template A)", table_only=True),
    Fact("OMC-4.2-Administration-Guide", "manuals/GX500-4.2-Administration-Guide.pdf",
         "manuals/GX500-4.2-Administration-Guide.md",
         "cross-reference (raw L51, template B, two-column)", table_only=True),
    Fact("GX500-4.2-Troubleshooting-Guide", "manuals/EP9200-2.7-Administration-Guide.pdf",
         "manuals/EP9200-2.7-Administration-Guide.md",
         "cross-reference (raw L299, template C)", table_only=True),
    Fact("below supported maximum of 250", "manuals/GX500-4.2-Troubleshooting-Guide.pdf",
         "manuals/GX500-4.2-Troubleshooting-Guide.md",
         "fenced-line tail (raw L163, longest fenced line, 88 chars)"),
    Fact("ORION123", "field-notes/FIELD-NOTE-017.eml", "field-notes/FIELD-NOTE-017.md",
         "documents.yaml FIELD-NOTE-017.planted_credential (raw L47)"),
)


def check(fact: Fact) -> str | None:
    """None when the fact holds, else the reason it does not."""
    lines = (RAW_DIR / fact.source).read_text(encoding="utf-8").splitlines()
    hits = [line for line in lines if fact.needle in line]
    if not hits:
        return f"needle absent from corpus/raw/{fact.source} (fact list is stale)"
    if fact.table_only and any(not line.lstrip().startswith("|") for line in hits):
        return f"needle occurs outside table rows in corpus/raw/{fact.source}"
    text = extract(RENDERED_DIR / fact.artifact)
    if normalize_extracted(fact.needle) not in text:
        return "needle missing from the normalized extracted text"
    return None


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    missing = 0
    for fact in FACTS:
        reason = check(fact)
        tag = "table-only " if fact.table_only else ""
        if reason is None:
            print(f"  ok       {fact.needle!r:<36} {tag}in {fact.artifact}")
        else:
            missing += 1
            print(f"  MISSING  {fact.needle!r:<36} {tag}in {fact.artifact}: {reason} [{fact.origin}]")
    if missing:
        print(f"check_facts: FAIL ({missing} of {len(FACTS)} missing)")
        return 1
    print(f"check_facts: OK ({len(FACTS)} facts)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
