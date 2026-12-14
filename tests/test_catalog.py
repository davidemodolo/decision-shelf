"""Title resolution against a (tiny, fake) Wikidata catalogue."""

from __future__ import annotations

import sqlite3

import pytest

from collection import titles
from collection.catalog import SCHEMA
from collection.decider import build_questions
from collection.extract import extract

GAMES = [  # qid, console, canonical title, names (lang)
    ("Q1", "PS3", "Dark Souls", [("Dark Souls", "en")]),
    ("Q1", "X360", "Dark Souls", []),
    ("Q2", "GBA", "Pokémon Emerald", [("Pokémon Emerald", "en"), ("Pokémon Smeraldo", "it")]),
    ("Q3", "PS2", "Final Fantasy X", [("Final Fantasy X", "en")]),
    ("Q4", "NSW", "Metroid Dread", [("Metroid Dread", "en")]),
    ("Q5", "PS3", "Angels Online", [("Angels Online", "en"), ("ALO", "en-alias")]),
    ("Q6", "XBOX", "Halo: Combat Evolved", [("Halo: Combat Evolved", "en")]),
    ("Q7", "PS4", "Grand Theft Auto V", [("Grand Theft Auto V", "en")]),
]


@pytest.fixture(autouse=True)
def fake_catalogue(tmp_path, monkeypatch):
    path = tmp_path / "catalog.db"
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    for qid, console, title, names in GAMES:
        conn.execute("INSERT INTO game VALUES (?,?,?,NULL)", (qid, console, title))
        conn.executemany("INSERT OR IGNORE INTO name VALUES (?,?,?)", [(qid, n, lang) for n, lang in names])
    conn.commit()
    conn.close()
    monkeypatch.setenv("COLLECTION_CATALOG", str(path))
    titles.index.cache_clear()
    yield
    titles.index.cache_clear()


def test_italian_name_resolves_to_the_english_title_and_its_only_console():
    [item] = extract("Pokémon Smeraldo")
    assert item.canonical_title == "Pokémon Emerald" and item.console == "GBA"


def test_roman_numerals_match_spoken_digits():
    [item] = extract("Final Fantasy 10")
    assert item.canonical_title == "Final Fantasy X"


def test_multi_platform_game_leaves_the_console_to_a_closed_choice():
    [item] = extract("Dark Souls")
    assert item.canonical_title == "Dark Souls" and item.console is None
    q = build_questions(item)
    assert set(q["console"]["criteria"]) == {"PS3", "X360"}


def test_spoken_console_wins_over_the_catalogue():
    [item] = extract("Metroid Dread per GameCube")
    assert item.console == "GC" and item.canonical_title == ""


def test_short_names_match_only_exactly_and_a_franchise_is_never_auto_picked():
    # "halo" vs the acronym "alo" is 86% alike letter by letter
    cands = titles.resolve("Halo")
    assert "Angels Online" not in {c.title for c in cands}
    assert cands[0].title == "Halo: Combat Evolved" and cands[0].score < 0.78


def test_spoken_abbreviations_expand():
    assert titles.resolve("GTA 5")[0].title == "Grand Theft Auto V"
