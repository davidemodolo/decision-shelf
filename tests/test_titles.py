"""Catalogue match: fuzzy retrieval proposes, the model picks."""

from __future__ import annotations

import sqlite3

import pytest

from collection import titles
from collection.catalog import SCHEMA
from collection.conversation import Conversation

from fake_model import ScriptedModel

GAMES = [  # qid, console, canonical title, names (lang)
    ("Q1", "PS3", "Dark Souls", [("Dark Souls", "en")]),
    ("Q1", "X360", "Dark Souls", []),
    ("Q2", "GBA", "Pokémon Emerald", [("Pokémon Emerald", "en"), ("Pokémon Smeraldo", "it")]),
    ("Q3", "PS2", "Final Fantasy X", [("Final Fantasy X", "en")]),
    ("Q4", "DS", "Professor Layton and the Curious Village",
     [("Professor Layton and the Curious Village", "en"), ("Il professor Layton e il paese dei misteri", "it")]),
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
    monkeypatch.setenv("COLLECTION_DATA", str(tmp_path))
    titles._index.cache_clear()
    yield
    titles._index.cache_clear()


def test_localised_names_retrieve_the_canonical_title():
    found = titles.candidates("professor Layton, il paese dei misteri")
    assert found[0] == titles.Candidate("Professor Layton and the Curious Village", "DS")


def test_roman_numerals_and_digits_retrieve_each_other():
    assert titles.candidates("Final Fantasy 10")[0].title == "Final Fantasy X"


def test_the_spoken_console_comes_first():
    assert titles.candidates("Dark Souls", "X360")[0] == titles.Candidate("Dark Souls", "X360")


def test_the_model_picks_or_refuses():
    model = ScriptedModel(catalog={"Pokémon Smeraldo": "Pokémon Emerald"})
    assert titles.match(model, "Pokémon Smeraldo") == titles.Match("Pokémon Emerald", "GBA", 0.9)
    assert titles.match(model, "Pokémon Rubino") is None


def test_the_catalogue_fills_the_console_but_never_overrides_a_spoken_one():
    script = {
        "Il paese dei misteri": {"about": "new", "title": "Il paese dei misteri"},
        "Dark Souls per Xbox 360": {"about": "new", "title": "Dark Souls", "console": "X360"},
    }
    catalog = {"Il paese dei misteri": "Professor Layton and the Curious Village", "Dark Souls": "Dark Souls"}
    conv = Conversation(backend=ScriptedModel(script, catalog))
    conv.hear("Il paese dei misteri")
    assert conv.draft.canonical_title == "Professor Layton and the Curious Village"
    assert (conv.draft.console, conv.draft.decisions["console"].source) == ("DS", "catalog")
    conv.hear("Dark Souls per Xbox 360")
    assert (conv.draft.console, conv.draft.decisions["console"].source) == ("X360", "voice")
