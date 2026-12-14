"""Spoken languages: only Whisper needs to know which one is spoken, the decision model reads any of them."""

from __future__ import annotations

import os
from dataclasses import dataclass

LANGUAGE_ENV = "COLLECTION_LANGUAGE"
FALLBACK_CODE = "it"


@dataclass(frozen=True)
class Language:
    code: str
    name: str


_LANGUAGES: dict[str, Language] = {
    lang.code: lang for lang in (Language("it", "Italiano"), Language("en", "English"))
}


class UnknownLanguage(ValueError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"unknown language {code!r} (available: {', '.join(_LANGUAGES)})")


def get_language(code: str | None) -> Language:
    """Language for a code such as ``it``, ``EN`` or ``en-US``; raises :class:`UnknownLanguage`."""
    key = (code or "").strip().lower().replace("_", "-").split("-")[0]
    try:
        return _LANGUAGES[key]
    except KeyError:
        raise UnknownLanguage(code or "") from None


def available_languages() -> list[dict[str, str]]:
    return [{"code": lang.code, "name": lang.name} for lang in _LANGUAGES.values()]


def default_language() -> Language:
    """Language named by ``COLLECTION_LANGUAGE`` (read on every call), Italian when unset."""
    return get_language(os.environ.get(LANGUAGE_ENV) or FALLBACK_CODE)


def resolve_language(language: Language | str | None) -> Language:
    if isinstance(language, Language):
        return language
    return get_language(language) if language else default_language()
