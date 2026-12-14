"""Spoken-language packs and their registry.

A pack holds every word-based piece of the pipeline, so supporting a language never touches shared code.
"""

from __future__ import annotations

import os
from typing import Any

from .base import DeciderTexts, Language, Rule, SummaryTexts
from .en import ENGLISH
from .it import ITALIAN

LANGUAGE_ENV = "COLLECTION_LANGUAGE"
FALLBACK_CODE = "it"

_PACKS: dict[str, Language] = {pack.code: pack for pack in (ITALIAN, ENGLISH)}


class UnknownLanguage(ValueError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"unknown language {code!r} (available: {', '.join(_PACKS)})")


def get_language(code: str | None) -> Language:
    """Pack for a code such as ``it``, ``EN`` or ``en-US``; raises :class:`UnknownLanguage`."""
    key = (code or "").strip().lower().replace("_", "-").split("-")[0]
    try:
        return _PACKS[key]
    except KeyError:
        raise UnknownLanguage(code or "") from None


def available_languages() -> list[dict[str, Any]]:
    return [
        {
            "code": pack.code,
            "name": pack.name,
            "example_sentence": pack.example_sentence,
            "voice_hints": list(pack.voice_hints),
        }
        for pack in _PACKS.values()
    ]


def default_language() -> Language:
    """Pack named by ``COLLECTION_LANGUAGE`` (read on every call), Italian when unset."""
    return get_language(os.environ.get(LANGUAGE_ENV) or FALLBACK_CODE)


def resolve_language(language: Language | str | None) -> Language:
    if isinstance(language, Language):
        return language
    return get_language(language) if language else default_language()


__all__ = [
    "DeciderTexts", "ENGLISH", "ITALIAN", "LANGUAGE_ENV", "Language", "Rule", "SummaryTexts",
    "UnknownLanguage", "available_languages", "default_language", "get_language", "resolve_language",
]
