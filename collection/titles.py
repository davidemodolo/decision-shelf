"""Spoken title -> canonical catalogue title: fuzzy retrieval proposes candidates, the decision model picks one or none."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from rapidfuzz import fuzz, process

from .decider import Backend
from .lexicon import CONSOLE_LABELS
from .understand import NOT_SAID

CANDIDATES = 8

_ROMAN = {"ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8",
          "ix": "9", "x": "10", "xi": "11", "xii": "12", "xiii": "13", "xiv": "14", "xv": "15", "xvi": "16"}


@dataclass(frozen=True)
class Candidate:
    title: str
    console: str | None


@dataclass(frozen=True)
class Match:
    title: str
    console: str | None
    conf: float


def fold(text: str) -> str:
    """Lowercase without accents: "Pokémon" -> "pokemon"."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()


def _norm(text: str) -> str:
    """Folded, punctuation-free, Roman numerals as digits, so "Final Fantasy VII" retrieves "Final Fantasy 7"."""
    return " ".join(_ROMAN.get(w, w) for w in re.sub(r"[^a-z0-9']+", " ", fold(text)).split())


@lru_cache(maxsize=1)
def _index() -> tuple[list[str], dict[str, list[Candidate]]]:
    from .catalog import load  # noqa: PLC0415

    by_name: dict[str, list[Candidate]] = {}
    for name, title, console, _qid in load():
        key = _norm(name)
        if key and Candidate(title, console) not in by_name.setdefault(key, []):
            by_name[key].append(Candidate(title, console))
    return list(by_name), by_name


def candidates(title: str, console: str | None = None) -> list[Candidate]:
    """The catalogue games whose names are closest to the spoken title, those on the spoken console first."""
    names, by_name = _index()
    query = _norm(title)
    if not query or not names:
        return []
    out: list[Candidate] = []
    for name, _score, _i in process.extract(query, names, scorer=fuzz.WRatio, limit=CANDIDATES * 3):
        for cand in by_name[name]:
            if cand not in out:
                out.append(cand)
    out.sort(key=lambda c: console is not None and c.console == console, reverse=True)
    return out[:CANDIDATES]


def match(backend: Backend, title: str, console: str | None = None) -> Match | None:
    """Ask the model which candidate, if any, is the game that was named."""
    options = candidates(title, console)
    if not options:
        return None
    criteria = {
        f"g{i}": f"{c.title} ({CONSOLE_LABELS.get(c.console or '', c.console or 'unknown platform')})"
        for i, c in enumerate(options)
    }
    criteria[NOT_SAID] = "None of these games"
    state = f"Spoken title: {title}" + (f"\nPlatform: {CONSOLE_LABELS.get(console, console)}" if console else "")
    [answers] = backend.ask([{"state": state, "questions": {
        "game": {"type": "choice", "instructions": "Which catalogue game is the spoken title?", "criteria": criteria},
    }}])
    raw = answers.get("game") or {}
    choice = raw.get("choice")
    conf = float(raw.get("confidence") or 0.0)
    if choice in (None, NOT_SAID):
        return None
    picked = options[int(choice[1:])]
    return Match(picked.title, picked.console, round(conf, 3))
