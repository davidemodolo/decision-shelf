"""Spoken title -> canonical title resolution.

Title names are open vocabulary, so they cannot be a fixed `choice` for the decision model.
Candidates come from fuzzy retrieval over a local catalogue (curated aliases + Wikidata), optionally reranked by the model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from rapidfuzz import fuzz, process

from .languages import Language, default_language
from .text import fold


@dataclass
class Candidate:
    title: str
    console: str | None
    score: float  # 0..1


# Language-neutral aliases: (canonical English title, console, brand, required token)
COMMON_ALIASES: dict[str, tuple[str, str | None, str, str | None]] = {
    "dread": ("Metroid Dread", "NSW", "Metroid", None),
    "prime trilogy": ("Metroid Prime Trilogy", "WII", "Metroid", None),
    "persona 5 royale": ("Persona 5 Royal", "PS5", "Persona", None),
}


@lru_cache(maxsize=None)
def aliases(lang: Language) -> dict[str, tuple[str, str | None, str, str | None]]:
    """Common aliases plus the pack's localised retail titles."""
    return {**COMMON_ALIASES, **lang.title_aliases}


BRANDS: tuple[str, ...] = (
    "Pokémon Mystery Dungeon",
    "Pokémon",
    "Professor Layton",
    "Super Mario",
    "Metroid",
    "Kingdom Hearts",
    "The Legend of Zelda",
    "Final Fantasy",
    "Fire Emblem",
    "Dragon Quest",
    "Animal Crossing",
    "Kirby",
    "Sonic",
    "Mario",
    "Spyro",
    "Crash Bandicoot",
)

@dataclass
class CatalogEntry:
    key: str  # folded
    title: str
    console: str | None


def _strip_region(text: str) -> str:
    for prefix in ("pal ", "jp ", "ntsc ", "us "):
        if text.startswith(prefix):
            return text[len(prefix):]
    return text


_ROMAN = {"ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8",
          "ix": "9", "x": "10", "xi": "11", "xii": "12", "xiii": "13", "xiv": "14", "xv": "15", "xvi": "16"}
# spoken abbreviations of long franchise names ("GTA 5", "FF 10")
_ABBR = {"gta": "grand theft auto", "ff": "final fantasy", "cod": "call of duty",
         "mgs": "metal gear solid", "kh": "kingdom hearts"}


def _norm(text: str) -> str:
    """Folded, punctuation-free, numerals as digits:
    "Final Fantasy VII: Crisis" -> "final fantasy 7 crisis"."""
    words = re.sub(r"[^a-z0-9']+", " ", fold(text)).split()
    return " ".join(_ABBR.get(w) or _ROMAN.get(w, w) for w in words)


@dataclass
class _Index:
    by_key: dict[str, list[CatalogEntry]]
    keys: list[str]
    keys_by_console: dict[str, list[str]]


@lru_cache(maxsize=None)
def index(lang: Language) -> _Index:
    """Curated aliases first, then the Wikidata catalogue; one name can map to several consoles."""
    by_key: dict[str, list[CatalogEntry]] = {}
    seen: set[tuple[str, str, str | None]] = set()

    def add(name: str, title: str, console: str | None) -> None:
        key = _norm(name)
        if len(key) < 2 or (key, title, console) in seen:
            return
        seen.add((key, title, console))
        by_key.setdefault(key, []).append(CatalogEntry(key, title, console))

    for alias, (title, console, _brand, _req) in aliases(lang).items():
        add(alias, title, console)
        add(title, title, console)

    from .catalog import load  # noqa: PLC0415
    for name, title, console, _qid in load():
        add(name, title, console)

    keys_by_console: dict[str, list[str]] = {}
    for key, entries in by_key.items():
        for console in {e.console for e in entries if e.console}:
            keys_by_console.setdefault(console, []).append(key)
    return _Index(by_key, list(by_key), keys_by_console)


def catalog(lang: Language | None = None) -> list[CatalogEntry]:
    return [e for entries in index(lang or default_language()).by_key.values() for e in entries]


_FOLDED_BRANDS = sorted({fold(b) for b in BRANDS} | {"the legend of zelda", "zelda"}, key=len, reverse=True)


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\b\d+\b", text)) - {"1"}


def _score(query: str, key: str, **_kw) -> float:
    """``token_set_ratio`` alone scores "metroid" vs "metroid dread" 100, so the min with ``token_sort_ratio`` makes missing words count.

    A different number is a different game.
    """
    if _numbers(query) != _numbers(key):
        return 0.0
    # "halo" vs "alo" (an acronym alias) is 86% alike letter by letter: on
    # strings this short similarity is noise, so they only match exactly
    if min(len(query), len(key)) <= 4:
        return 100.0 if query == key else 0.0
    # "pokemon shield" vs "pokemon smeraldo": the shared brand is no evidence
    for brand in _FOLDED_BRANDS:
        if query.startswith(brand + " ") and key.startswith(brand + " "):
            query, key = query[len(brand) + 1:], key[len(brand) + 1:]
            break
    return min(fuzz.token_set_ratio(query, key), fuzz.token_sort_ratio(query, key))


def _retrieve(q: str, pool: list[str], n: int = 30) -> set[str]:
    """Cheap prefilter before the exact score."""
    if not pool:
        return set()
    hits = process.extract(q, pool, scorer=fuzz.token_sort_ratio, limit=n)
    hits += process.extract(q, pool, scorer=fuzz.token_set_ratio, limit=n)
    return {key for key, _s, _i in hits}


def resolve(
    query: str, console: str | None = None, limit: int = 5, lang: Language | None = None,
) -> list[Candidate]:
    """Return ranked title candidates for a free-text query."""
    q = _norm(query)
    if not q:
        return []
    lang = lang or default_language()
    idx = index(lang)
    known = aliases(lang)
    out: dict[tuple[str, str | None], Candidate] = {}

    def offer(title: str, con: str | None, s: float) -> None:
        # a title known only on another console is another game (Metroid
        # Dread is not a GameCube game): an alternative, never auto-accepted
        if console and con and con != console:
            s *= 0.75
        k = (title, con or console)
        if k not in out or s > out[k].score:
            out[k] = Candidate(title, con or console, s)

    # 1. exact alias / name ("pokemon smeraldo" -> alias "smeraldo")
    keys = [q]
    for brand in _FOLDED_BRANDS:
        if q.startswith(brand + " "):
            keys.append(q[len(brand) + 1:])
    for key in keys:
        if key in known:
            title, con, _b, req = known[key]
            if req is None or req in q:
                offer(title, con, 0.95)
    for e in idx.by_key.get(q, []):
        offer(e.title, e.console, 0.92)

    # 2. fuzzy retrieval, on the spoken console first
    pools = [idx.keys_by_console.get(console, [])] if console else []
    pools.append(idx.keys)
    for pool in pools:
        for key in _retrieve(q, pool):
            score = _score(q, key)
            if score < 55:
                continue
            for e in idx.by_key[key]:
                offer(e.title, e.console, score / 100.0)
        if out and max(c.score for c in out.values()) >= 0.78:
            break

    # 3. a bare short name ("Halo") is a franchise, not a game: offer the games
    #    that start with it as alternatives, below the auto-accept threshold
    if len(q) <= 4 and not any(c.score >= 0.78 for c in out.values()):
        pool = idx.keys_by_console.get(console, idx.keys) if console else idx.keys
        for key in pool:
            if key.startswith(q + " "):
                for e in idx.by_key[key]:
                    offer(e.title, e.console, 0.6)

    ranked = sorted(out.values(), key=lambda c: c.score, reverse=True)
    if console:
        ranked.sort(key=lambda c: (c.console == console, c.score), reverse=True)
    return ranked[:limit]


def consoles_of(title: str, candidates: list[Candidate]) -> list[str]:
    """Consoles a resolved title exists on, as far as the candidates say."""
    return sorted({c.console for c in candidates if c.title == title and c.console})


def split_brand(title: str) -> tuple[str, str]:
    """Split a leading known brand from the rest of the title."""
    folded = fold(title)
    for brand in BRANDS:
        fb = fold(brand)
        if folded.startswith(fb + " ") or folded == fb:
            rest = title[len(brand):].strip()
            # a lone brand ("Metroid") is the title itself, not brand + title
            return (brand, rest) if rest else ("", title)
    return "", title
