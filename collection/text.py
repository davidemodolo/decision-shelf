"""Text normalisation helpers for spoken input.

Folding is length preserving, so a match on the folded copy can be masked out of the original and the title keeps its casing.
"""

from __future__ import annotations

import re
import unicodedata

from .languages import Language, default_language

_SUBSTITUTIONS = {
    "\u2019": "'",  # ’
    "\u2018": "'",  # ‘
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "-",
    "\u2026": "...",
    "\u00a0": " ",
}


def fold_char(ch: str) -> str:
    d = unicodedata.normalize("NFKD", ch)
    base = d[0] if d else ch
    low = base.lower()
    return low[0] if len(low) != 1 else low


def fold(text: str) -> str:
    """Lowercase + strip accents, guaranteed to preserve length."""
    out = []
    for ch in text:
        ch = _SUBSTITUTIONS.get(ch, ch)
        if len(ch) != 1:
            out.append(ch[0])
        else:
            out.append(fold_char(ch))
    return "".join(out)


def mask(text: str, spans: list[tuple[int, int]]) -> str:
    if not spans:
        return text
    buf = list(text)
    for start, end in spans:
        for i in range(max(0, start), min(len(buf), end)):
            buf[i] = "\x00"
    return "".join(buf)


def collapse(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[^\w\s'&+\-.:/]", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" -_.,;:/")
    return text


def title_case(text: str, lang: Language | None = None) -> str:
    """Light title casing that keeps digits, acronyms and short words sane."""
    small = (lang or default_language()).title_small_words
    words = text.split()
    out = []
    for idx, w in enumerate(words):
        if w.isupper() and len(w) > 1:
            out.append(w)
        elif idx > 0 and w.lower() in small:
            out.append(w.lower())
        else:
            out.append(w[:1].upper() + w[1:] if w else w)
    return " ".join(out)
