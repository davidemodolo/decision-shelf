"""Text normalisation for catalogue lookups."""

from __future__ import annotations

import unicodedata


def fold(text: str) -> str:
    """Lowercase without accents: "Pokémon" -> "pokemon"."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()
