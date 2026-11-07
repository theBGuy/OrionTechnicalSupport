"""Static configuration for the corpus renderer: paths, page geometry, the
document -> format/template assignment table, scanned-tier (SCAN) parameters
and the .eml sender table.

The assignment table is the single source of truth for what each corpus
document becomes; render.py fails loudly when the corpus census and this
table disagree on count or ids.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOL_DIR.parents[1]
RAW_DIR = REPO_ROOT / "corpus" / "raw"
RENDERED_DIR = REPO_ROOT / "corpus" / "rendered"
BUILD_DIR = TOOL_DIR / "build"
TEMPLATES_DIR = TOOL_DIR / "templates"
PROBE_DIR = BUILD_DIR / "probe"
PROBE_MARKER = PROBE_DIR / "PASSED"

MM = 72.0 / 25.4  # PDF points per millimetre
BAND_MM = 15.0  # running header/footer bands (structure contract v2 section 2)

FORMATS = ("pdf", "pdf_scanned", "html", "eml", "yaml")
FORMAT_TOTALS = {"pdf": 24, "pdf_scanned": 3, "html": 16, "eml": 2, "yaml": 9}
EXTENSIONS = {"pdf": "pdf", "pdf_scanned": "pdf", "html": "html", "eml": "eml", "yaml": "yaml"}


@dataclass(frozen=True)
class PageGeometry:
    """Chromium page.pdf margins. Body content lives inside these margins, so
    the 15 mm furniture bands (inside the 20 mm top/bottom margins) never
    receive document content."""
    top_mm: float = 20.0
    bottom_mm: float = 20.0
    side_mm: float = 18.0


PDF_TEMPLATES = ("A", "B", "C", "M", "L")
GEOMETRY = {
    "A": PageGeometry(),
    "B": PageGeometry(side_mm=14.0),
    "C": PageGeometry(),
    "M": PageGeometry(),
    "L": PageGeometry(),
}


@dataclass(frozen=True)
class ScanParams:
    """The designated retune surface for the scanned tier. Retune order when
    the extractor's OCR gate reports misses (contract v2 section 6):
    noise_sigma -> watermark_opacity -> max_rotation_deg -> dpi.
    Re-render only the scanned docs with `render.py --scanned`."""
    dpi: int = 200
    max_rotation_deg: float = 0.4
    noise_sigma: float = 6.0
    jpeg_quality: int = 70
    watermark_opacity: float = 0.12


SCAN = ScanParams()


@dataclass(frozen=True)
class DocSpec:
    family: str  # output sub-directory under corpus/rendered (mirrors corpus/raw)
    fmt: str  # pdf | pdf_scanned | html | eml | yaml
    template: str  # A B C M L (PDF), RN SW (HTML), EML, COPY


def _many(ids: list[str], family: str, fmt: str, template: str) -> dict[str, DocSpec]:
    return {i: DocSpec(family, fmt, template) for i in ids}


_SITES = ("ALPHA", "BRAVO", "CHARLIE")

DOCS: dict[str, DocSpec] = {
    # Manuals: A classic = OCM + OMC, B two-column = GX500, C modern = EP9200.
    **_many([
        "OCM-4.2-Administration-Guide",
        "OCM-4.2-Maintenance-Guide",
        "OCM-4.2-Installation-Guide",
        "OMC-4.2-Administration-Guide",
    ], "manuals", "pdf", "A"),
    "OCM-4.1-Administration-Guide": DocSpec("manuals", "pdf_scanned", "A"),
    **_many([
        "GX500-4.2-Administration-Guide",
        "GX500-4.2-Hardware-Guide",
        "GX500-4.2-Troubleshooting-Guide",
    ], "manuals", "pdf", "B"),
    **_many([
        "EP9200-2.7-Administration-Guide",
        "EP9200-2.7-User-Guide",
    ], "manuals", "pdf", "C"),
    **_many([
        "OCM-4.2.3-Release-Notes",
        "OCM-4.2.4-Release-Notes",
        "OCM-4.2.5-Release-Notes",
        "GX500-4.1-Release-Notes",
        "GX500-4.2-Release-Notes",
        "EP9200-2.7.1-Release-Notes",
        "EP9200-2.7.2-Release-Notes",
    ], "release-notes", "html", "RN"),
    **_many([
        "TSB-2026-002", "TSB-2026-005", "TSB-2026-008", "TSB-2026-011",
        "TSB-2026-014", "TSB-2026-017", "TSB-2026-019", "TSB-2026-021",
        "TSB-2026-024", "TSB-2026-026", "TSB-2026-028", "TSB-2026-029",
    ], "tsb", "pdf", "M"),
    **_many(["TSB-2025-022", "TSB-2025-031"], "tsb", "pdf_scanned", "M"),
    **_many(["PCN-2025-011", "PCN-2026-003", "PCN-2026-007"], "pcn", "pdf", "L"),
    **_many(["FIELD-NOTE-017", "FIELD-NOTE-023"], "field-notes", "eml", "EML"),
    **_many([f"SITE-{s}-{k}" for s in _SITES
             for k in ("EQUIPMENT-INVENTORY", "NETWORK-CONFIG", "SOFTWARE-BASELINE")],
            "sites", "yaml", "COPY"),
    **_many([f"SITE-{s}-{k}" for s in _SITES
             for k in ("OVERVIEW", "CHANGE-LOG", "MAINTENANCE-HISTORY")],
            "sites", "html", "SW"),
}

SCANNED_IDS = tuple(sorted(i for i, s in DOCS.items() if s.fmt == "pdf_scanned"))

# Diagonal watermark word per status; only the scanned intermediates carry one.
WATERMARK_WORDS = {"superseded": "SUPERSEDED", "archived": "ARCHIVED"}

# .eml furniture: invented addresses under a reserved-style domain (color only,
# no technical constants).
EML_DOMAIN = "field.orion.example"
EML_TO = f"Orion Field Technicians <field-techs@{EML_DOMAIN}>"
EML_FROM = {
    "FIELD-NOTE-017": f'"D. K." <dk@{EML_DOMAIN}>',
    "FIELD-NOTE-023": f'"Field Technician" <tech23@{EML_DOMAIN}>',
}


def output_relpath(document_id: str) -> str:
    spec = DOCS[document_id]
    return f"{spec.family}/{document_id}.{EXTENSIONS[spec.fmt]}"


def tool_fingerprint() -> str:
    """Hash of every renderer source, template and pin; the probe marker is
    valid only for the exact tree it passed against."""
    h = hashlib.sha256()
    paths = sorted(TOOL_DIR.glob("*.py")) + sorted(TEMPLATES_DIR.glob("*"))
    paths.append(TOOL_DIR / "requirements-dev.txt")
    for p in paths:
        h.update(p.relative_to(TOOL_DIR).as_posix().encode("utf-8"))
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()
