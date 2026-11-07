"""Image-only scanned PDFs (structure contract v2, pt 6): OCR with
rapidocr-onnxruntime, one section per page.

A scan has no outline, so structure degrades honestly. Each page's text
before its first numbered heading is section <document_id>#page-<N>
(heading "Page <N>", level 1). A line shaped like a numbered heading
("6.2 Default health-check interval") opens section
<document_id>#page-<N>-<heading-slug>, with the heading line excluded from the
body and level 1 + numbering depth. A whole-page section buried five topics
in one chunk that ranked below the evidence cut. Unnumbered headings (titles,
SUPERSEDED banners) are not recovered. Sections never span pages
(page_start = page_end = N), positions run in document order, and an empty
section is skipped with its position consumed. Misses of registry facts are
reported to the orchestrator, which directs any render-side retune; nothing
here tunes the scans.

Departures from RapidOCR's one-call API, each measured on this corpus:
  - Its default 2000 px side limit downsamples a 300 DPI A4 page, which cost
    whole lines and most word spaces; detection still runs on the reduced
    page, but recognition reads crops cut from the full-resolution raster.
  - The page is rasterized in grayscale with near-white pixels whitened: the
    status watermark is light gray and its huge glyphs otherwise come back as
    text and garble the lines they cross (a whole reference line was lost).
  - Its Chinese/English recognizer still drops some inter-word spaces, which
    are restored where the crop's ink projection shows a word-sized gap
    between two recognized characters.
  - The 180-degree angle classifier is skipped: scans are upright by contract
    (rotation cap 0.4 deg) and it flipped real bullet lines into garbage.
  - Template A's old-style figures make "0" read as "o"; inside a token that
    has digits, an o-run bounded by digits is read back as zeros.
  - Bullets come back as a leading "." or middle dot; they become list items.
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pymupdf

from ..parse import Document, Section, _slug
from ..textnorm import clean_extracted, normalize_extracted
from .layout import FURNITURE_BAND_PT, TextLine, render
from .manifest import ManifestEntry, new_document

DPI = 300
SCALE = DPI / 72
# Gray levels at or above this are paper or watermark, not ink. Measured on the
# rendered scans: watermark pixels never go below 204; 200 beat 190 (which
# thinned glyphs into "0n" for "on") and a linear stretch (which split words).
# A darker watermark from a render retune would need this re-measured.
WHITE_POINT = 200
LINE_TOLERANCE = 0.6  # x median box height: boxes on one text line (rotation cap 0.4 deg)
PARAGRAPH_GAP = 1.5  # x median box height: center-to-center distance that starts a paragraph
# x median box height: taller boxes are watermark glyphs that survived the
# whitening (unwhitened they measured 4.6-10x; real text stays under 2.5x).
OVERSIZED_BOX = 4.0
# Word gap: blank run wider than this share of the crop's box height. Swept on
# the three scans: 0.12 split 306 words, 0.16 split 14, 0.20-0.30 split none.
SPACE_GAP = 0.20
INK_NOISE = 1  # ink pixels per column still counted as blank (scan speckle)
_NO_SPACE_BEFORE = set(".,:;)]}!?%")
_NO_SPACE_AFTER = set("([{/-")
_TOKEN = re.compile(r"[A-Za-z0-9]+")
_O_RUN = re.compile(r"[oO]+")
_NUMBERED_HEADING = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+\S")
# Heading guards, tuned on the three scans: real numbered headings run up to
# 45 characters with no closing punctuation; numbered list items are longer
# or end like a sentence (".", ":").
HEADING_MAX_CHARS = 60
_HEADING_NEVER_ENDS = set(".:;,!?")
TOC_FRACTION = 0.5  # more contents entries than this share of lines: a contents page
_TOC_PAGE_NUMBER = re.compile(r"\s\d+$")  # "6.2 Default health-check interval 9"
# A line-initial period or dot before a word is a recognized bullet glyph;
# real text never starts that way.
_OCR_BULLET = re.compile("^[.\u00b7\u2022]\\s*(?=[A-Za-z(])")

_engine = None


def _ocr_engine():
    """Lazily constructed: model load is slow and only scanned docs need it."""
    global _engine
    if _engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _engine = RapidOCR()
    return _engine


@dataclass
class _Box:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str

    @property
    def ymid(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def height(self) -> float:
        return self.y1 - self.y0


def restore_spaces(text: str, crop: np.ndarray, info: list) -> str:
    """Insert spaces the recognizer omitted, at blank ink columns wider than a
    word gap that fall between two recognized characters' CTC positions."""
    col_num, _words, word_cols, _states, _confs = info
    cols = [c for w in word_cols for c in w]
    if len(cols) != len(text) or col_num <= 0 or len(text) < 2:
        return text
    h, w = crop.shape[:2]
    gray = crop.mean(axis=2) if crop.ndim == 3 else crop.astype(np.float32)
    lo, hi = float(gray.min()), float(gray.max())
    if hi - lo < 32:
        return text
    ink = gray < min(128.0, (lo + hi) / 2)
    blank = ink[int(h * 0.15):int(h * 0.85)].sum(axis=0) <= INK_NOISE
    inked = np.flatnonzero(~blank)
    if inked.size == 0:
        return text
    min_gap = SPACE_GAP * h
    gaps: list[float] = []
    x = int(inked[0])
    end = int(inked[-1])
    while x <= end:
        if blank[x]:
            start = x
            while x <= end and blank[x]:
                x += 1
            if x - start >= min_gap:
                gaps.append((start + x) / 2)
        else:
            x += 1
    if not gaps:
        return text
    px = w / col_num
    centers = [(c + 0.5) * px for c in cols]
    out = [text[0]]
    for i in range(1, len(text)):
        a, b = text[i - 1], text[i]
        if (a != " " and b != " " and b not in _NO_SPACE_BEFORE and a not in _NO_SPACE_AFTER
                and not (a.isdigit() and b == ".") and not (a == "." and b.isdigit())
                and any(centers[i - 1] < g < centers[i] for g in gaps)):
            out.append(" ")
        out.append(b)
    return "".join(out)


def fix_digit_o(text: str) -> str:
    """Read an o/O run as zeros inside a token that has digits, when the run
    is bounded by digits or the token edge on both sides ("GX5oo", "3o",
    "5o92"); a letter on either side ("Proto3") leaves it alone."""
    def token(m: re.Match) -> str:
        tok = m.group(0)
        if not any(c.isdigit() for c in tok):
            return tok

        def run(r: re.Match) -> str:
            left = tok[r.start() - 1] if r.start() > 0 else ""
            right = tok[r.end()] if r.end() < len(tok) else ""
            if (left.isdigit() or right.isdigit()) and not left.isalpha() and not right.isalpha():
                return "0" * len(r.group(0))
            return r.group(0)
        return _O_RUN.sub(run, tok)
    return _TOKEN.sub(token, text)


def _whiten(gray: np.ndarray) -> np.ndarray:
    """Paper and watermark (lighter than WHITE_POINT) become pure white."""
    return np.where(gray >= WHITE_POINT, 255, gray).astype(np.uint8)


def ocr_page(page: pymupdf.Page) -> list[_Box]:
    """OCR one page; boxes in page points, furniture bands dropped."""
    eng = _ocr_engine()
    pix = page.get_pixmap(matrix=pymupdf.Matrix(SCALE, SCALE), colorspace=pymupdf.csGRAY,
                          alpha=False)
    gray = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.stride)[:, :pix.width]
    full = eng.load_img(_whiten(gray))
    small, ratio_h, ratio_w = eng.preprocess(full)
    boxes, _ = eng.auto_text_det(small)
    if boxes is None or len(boxes) == 0:
        return []
    scale = np.array([ratio_w, ratio_h], dtype=np.float32)
    boxes_full = [np.asarray(b, dtype=np.float32) * scale for b in boxes]
    crops = eng.get_crop_img_list(full, boxes_full)
    rec, _ = eng.text_rec(crops, True)

    height = page.rect.height
    out: list[_Box] = []
    for box, crop, (text, score, info) in zip(boxes_full, crops, rec):
        if score < eng.text_score or not text.strip():
            continue
        xs, ys = box[:, 0] / SCALE, box[:, 1] / SCALE
        b = _Box(float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max()),
                 fix_digit_o(restore_spaces(text, crop, info)))
        if FURNITURE_BAND_PT < b.ymid < height - FURNITURE_BAND_PT:
            out.append(b)
    return out


def page_lines(boxes: list[_Box], pno: int) -> list[TextLine]:
    """Group boxes into text lines (y then x) with paragraph ids."""
    if not boxes:
        return []
    med_h = statistics.median(b.height for b in boxes)
    boxes = [b for b in boxes if b.height <= OVERSIZED_BOX * med_h]
    med_h = statistics.median(b.height for b in boxes)
    lines: list[list[_Box]] = []
    for b in sorted(boxes, key=lambda b: b.ymid):
        if lines:
            cur = lines[-1]
            if abs(b.ymid - statistics.fmean(x.ymid for x in cur)) <= LINE_TOLERANCE * med_h:
                cur.append(b)
                continue
        lines.append([b])
    elements: list[TextLine] = []
    para = 0
    prev_mid: float | None = None
    for ln in lines:
        ln.sort(key=lambda b: b.x0)
        mid = statistics.fmean(b.ymid for b in ln)
        if prev_mid is not None and mid - prev_mid > PARAGRAPH_GAP * med_h:
            para += 1
        prev_mid = mid
        text = _OCR_BULLET.sub("\u2022 ", " ".join(b.text.strip() for b in ln))
        elements.append(TextLine(
            pno, ln[0].x0, min(b.y0 for b in ln), max(b.x1 for b in ln),
            max(b.y1 for b in ln), text, para))
    return elements


def _heading_number(text: str) -> tuple[int, ...] | None:
    """The section number of a line shaped like a numbered heading: short and
    without the closing punctuation that list items and sentences carry."""
    t = normalize_extracted(text)
    m = _NUMBERED_HEADING.match(t)
    if not m or len(t) > HEADING_MAX_CHARS or t[-1] in _HEADING_NEVER_ENDS:
        return None
    return tuple(int(p) for p in m.group(1).split("."))


def _is_toc_page(lines: list[TextLine]) -> bool:
    """A page whose lines are mostly numbered entries ending in a page number
    is a table of contents. Counting every numbered line instead would also
    catch body pages that are mostly numbered procedure steps."""
    entries = 0
    for ln in lines:
        t = normalize_extracted(ln.text)
        if _NUMBERED_HEADING.match(t) and _TOC_PAGE_NUMBER.search(t):
            entries += 1
    return entries > TOC_FRACTION * len(lines)


def _follows(last: tuple[int, ...] | None, num: tuple[int, ...]) -> bool:
    """Headings advance through the document: a number must sort after the
    previous heading's and may open at most the next chapter. A numbered list
    item restarting at 1 (or skipping chapters) fails this."""
    return last is None or (num > last and num[0] <= last[0] + 1)


def extract_scanned(entry: ManifestEntry, corpus_dir: Path) -> Document:
    path = corpus_dir / entry.file
    raw = path.read_bytes()
    doc = new_document(entry, corpus_dir, raw)

    # (id base, heading, level, page, lines) in document order. Each page opens
    # with its own unheaded segment; numbered headings split it further.
    segments: list[tuple[str, str, int, int, list[TextLine]]] = []
    last: tuple[int, ...] | None = None
    with pymupdf.open(stream=raw, filetype="pdf") as pdf:
        for page in pdf:
            n = page.number + 1
            lines = page_lines(ocr_page(page), n)
            segments.append((f"page-{n}", f"Page {n}", 1, n, []))
            toc = _is_toc_page(lines)
            for ln in lines:
                num = None if toc else _heading_number(ln.text)
                if num is not None and _follows(last, num):
                    last = num
                    heading = ln.text.strip()
                    segments.append((f"page-{n}-{_slug(heading)}", heading, 1 + len(num), n, []))
                else:
                    segments[-1][4].append(ln)

    # Same numbering rules as every other format: -N suffixes for repeated
    # ids, and an empty segment is skipped but still consumes its position.
    used: dict[str, int] = {}
    for pos, (base, heading, level, n, lines) in enumerate(segments):
        used[base] = used.get(base, 0) + 1
        if used[base] > 1:
            base = f"{base}-{used[base]}"
        text = clean_extracted(render(lines)).strip()
        if not text:
            continue
        doc.sections.append(Section(
            section_id=f"{doc.document_id}#{base}", heading=heading, level=level,
            position=pos, text=text, page_start=n, page_end=n,
        ))
    if not doc.sections:
        raise ValueError(f"{path}: OCR produced no text on any page")
    return doc
