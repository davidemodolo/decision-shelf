"""Databases written by earlier versions are upgraded on first connection."""

from __future__ import annotations

import sqlite3

from collection import db

OLD_SCHEMA = """
CREATE TABLE items (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL DEFAULT 'game', brand TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL DEFAULT '', canonical_title TEXT NOT NULL DEFAULT '', console TEXT, language TEXT,
    has_game INTEGER NOT NULL DEFAULT 1, has_box INTEGER NOT NULL DEFAULT 0, has_manual INTEGER NOT NULL DEFAULT 0,
    has_extras INTEGER NOT NULL DEFAULT 0, sealed INTEGER NOT NULL DEFAULT 0, edition TEXT NOT NULL DEFAULT '',
    condition_score INTEGER, notes TEXT NOT NULL DEFAULT '', quantity INTEGER NOT NULL DEFAULT 1,
    set_name TEXT NOT NULL DEFAULT '', card_number TEXT NOT NULL DEFAULT '', variant TEXT NOT NULL DEFAULT '',
    grade TEXT NOT NULL DEFAULT '', transcript TEXT NOT NULL DEFAULT '', confidence REAL NOT NULL DEFAULT 0,
    needs_review INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE INDEX idx_items_kind ON items(kind);
INSERT INTO items (title, canonical_title, console, has_box, created_at, updated_at)
VALUES ('Pokémon Smeraldo', 'Pokémon Emerald', 'GBA', 1, 'then', 'then');
"""


def test_an_old_database_is_upgraded_and_its_items_stay_correctable(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:
        conn.executescript(OLD_SCHEMA)

    with db.connection(path) as conn:
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(items)")}
        item = db.row_to_item(db.get(conn, 1))

    assert not columns & set(db.OBSOLETE)
    assert (item.title, item.console, item.has_box, item.has_manual) == ("Pokémon Smeraldo", "GBA", True, False)
    sources = {name: d.source for name, d in item.decisions.items()}
    assert sources["console"] == "voice" and sources["canonical_title"] == "catalog"
    assert item.set("console", "NDS", 0.9, "voice")


def test_a_saved_item_comes_back_unchanged(tmp_path):
    from collection.item import Item

    item = Item()
    item.set("title", "Dark Souls", 0.9, "voice")
    item.set("has_box", True, 0.5, "assumed")
    item.set("condition_score", 8, 1.0, "user")
    with db.connection(tmp_path / "items.db") as conn:
        back = db.row_to_item(db.get(conn, db.insert(conn, item)))
    assert back == item
