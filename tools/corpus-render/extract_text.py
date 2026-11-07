"""Print the normalized text of one rendered corpus artifact (advisory).

    python tools/corpus-render/extract_text.py <file> [--start-page N]

pdf: pymupdf text of every page from the content start page on, with the
15 mm header/footer bands clipped. html: text inside <main> only. eml: the
message body. yaml: the file text as-is. Every format then goes through
normalize_extracted.

For a file under corpus/rendered the start page defaults to the manifest's
content_start_page; elsewhere it defaults to 1.
"""
from __future__ import annotations

import argparse
import email
import email.policy
import re
import sys
import unicodedata
from html.parser import HTMLParser
from pathlib import Path

import pymupdf
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import BAND_MM, MM, RENDERED_DIR  # noqa: E402

# ADVISORY copy of structure contract v2 section 7. The owner is
# orion_worker.textnorm.normalize_extracted (apps/ai-worker); the
# authoritative fidelity gate imports that function. Keep this copy
# character-for-character in step with it: drift on the U+2011 class
# recreates the project's measured non-breaking-hyphen eval bug.
_FOLD = str.maketrans({
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-",
    "\u2014": "-", "\u2015": "-", "\u2212": "-",
    "\u2018": "'", "\u2019": "'",
    "\u201c": '"', "\u201d": '"',
})
_HYPHEN_WRAP = re.compile(r"-\s+(?=[^\W_])")
_WHITESPACE = re.compile(r"\s+")


def normalize_extracted(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u00ad", "")
    text = text.translate(_FOLD)
    text = _HYPHEN_WRAP.sub("-", text)
    text = _WHITESPACE.sub(" ", text)
    return text.strip()


def pdf_text(path: Path, start_page: int = 1, clip_bands: bool = True) -> str:
    band = BAND_MM * MM
    parts: list[str] = []
    with pymupdf.open(path) as doc:
        for page in doc:
            if page.number + 1 < start_page:
                continue
            r = page.rect
            clip = pymupdf.Rect(r.x0, r.y0 + band, r.x1, r.y1 - band) if clip_bands else None
            parts.append(page.get_text("text", clip=clip))
    return "\n".join(parts)


_BLOCK_TAGS = {
    "p", "div", "li", "ul", "ol", "tr", "td", "th", "table", "thead", "tbody",
    "pre", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6", "br", "hr",
    "section", "article", "dl", "dt", "dd",
}


class _MainText(HTMLParser):
    """Collects text inside <main>, separating block elements."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.skip = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "main":
            self.depth += 1
        elif tag in ("script", "style"):
            self.skip += 1
        if self.depth and tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "main":
            self.depth -= 1
        elif tag in ("script", "style"):
            self.skip -= 1
        if self.depth and tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self.depth and not self.skip:
            self.parts.append(data)


def html_text(path: Path) -> str:
    p = _MainText()
    p.feed(path.read_text(encoding="utf-8"))
    p.close()
    return "".join(p.parts)


def eml_text(path: Path) -> str:
    msg = email.message_from_bytes(path.read_bytes(), policy=email.policy.default)
    body = msg.get_body(preferencelist=("plain",))
    if body is None:
        raise ValueError(f"{path}: no text/plain body")
    return body.get_content()


def manifest_start_page(path: Path) -> int:
    """content_start_page from corpus/rendered/manifest.yaml, or 1 when the
    file is not a committed artifact."""
    try:
        rel = path.resolve().relative_to(RENDERED_DIR.resolve()).as_posix()
    except ValueError:
        return 1
    manifest = RENDERED_DIR / "manifest.yaml"
    data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
    for entry in data["documents"]:
        if entry["file"] == rel:
            return int(entry["content_start_page"])
    raise ValueError(f"{rel}: not listed in {manifest}")


def extract(path: Path, start_page: int | None = None) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        sp = manifest_start_page(path) if start_page is None else start_page
        raw = pdf_text(path, sp)
    elif suffix == ".html":
        raw = html_text(path)
    elif suffix == ".eml":
        raw = eml_text(path)
    elif suffix in (".yaml", ".yml"):
        raw = path.read_text(encoding="utf-8")
    else:
        raise ValueError(f"{path}: unsupported artifact type {suffix!r}")
    return normalize_extracted(raw)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", type=Path)
    ap.add_argument("--start-page", type=int, default=None,
                    help="first PDF page to read (default: manifest content_start_page, else 1)")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    print(extract(args.file, args.start_page))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
