"""Text normalization for extracted corpus text (structure contract v2, pt 7).

This module is the ONE owner of the algorithm. The extraction fidelity gate
imports normalize_extracted for every fact match, applied to needle and
haystack alike; tools/corpus-render carries an advisory copy that must stay
character-for-character in step with this one.

Two layers, so stored content and match-time text can never drift:
  clean_extracted     : the stored form (newline-preserving): NFKC, soft
                        hyphen removal, ASCII fold of dashes and curly quotes.
  normalize_extracted : clean_extracted + hyphen-wrap rejoin + whitespace
                        collapse + strip. Match time only, never stored.

Pure stdlib by design: the gate and the advisory copy both import it without
the PDF/OCR stack.
"""
from __future__ import annotations

import re
import unicodedata

# NFKC already rewrites U+2011 (non-breaking hyphen) to U+2010, so the U+2010
# entry is what actually folds the gpt-oss non-breaking-hyphen class; U+2011
# stays listed for readers matching this table against the contract text.
_FOLD = str.maketrans({
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-",
    "\u2014": "-", "\u2015": "-", "\u2212": "-",
    "\u2018": "'", "\u2019": "'",
    "\u201c": '"', "\u201d": '"',
})

# Known quirk: after dash folding this also joins SPACED dashes ("Five \u2014 A"
# becomes "Five -A"). Needle and haystack get the same treatment, so matching
# holds; stored content is unaffected because this layer is match-time only.
_HYPHEN_WRAP = re.compile(r"-\s+(?=[^\W_])")
_WHITESPACE = re.compile(r"\s+")


def clean_extracted(text: str) -> str:
    """Stored form: NFKC, U+00AD removed, dashes/quotes folded to ASCII.
    Newlines and spacing are preserved for display."""
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u00ad", "")
    return text.translate(_FOLD)


def normalize_extracted(text: str) -> str:
    """Match-time form: clean_extracted, then hyphen-wrap rejoin, every
    whitespace run (newlines included) collapsed to one space, stripped."""
    text = clean_extracted(text)
    text = _HYPHEN_WRAP.sub("-", text)
    text = _WHITESPACE.sub(" ", text)
    return text.strip()
