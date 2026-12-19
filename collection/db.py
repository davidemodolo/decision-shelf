"""SQLite storage: one ``items`` table whose columns are the fields of :class:`collection.item.Item`.

Each row also keeps who set each field (``decisions``, JSON), so a reopened item behaves exactly as before saving.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, TextIO

from .env import data_dir
from .item import FIELD_DEFAULTS, FIELD_TYPES, Decision, Item, base_type, coerce, optional

#: Stored but derived from the item, for listing and filtering without loading it.
DERIVED = ("confidence", "needs_review")
COLUMNS: tuple[str, ...] = (*FIELD_TYPES, *DERIVED, "decisions")
#: Columns of earlier versions, dropped on first connection.
OBSOLETE = ("kind", "brand", "set_name", "card_number", "variant", "grade")


def db_path() -> Path:
    return data_dir() / "collection.db"


def _column_sql(name: str) -> str:
    sql_type = {bool: "INTEGER", int: "INTEGER", str: "TEXT"}[base_type(name)]
    if optional(name):
        return f"{name} {sql_type}"
    default = FIELD_DEFAULTS[name]
    literal = int(default) if isinstance(default, (bool, int)) else f"'{default}'"
    return f"{name} {sql_type} NOT NULL DEFAULT {literal}"


_EXTRA_COLUMNS = {
    "confidence": "confidence REAL NOT NULL DEFAULT 0",
    "needs_review": "needs_review INTEGER NOT NULL DEFAULT 0",
    "decisions": "decisions TEXT NOT NULL DEFAULT '{}'",
}
_DEFINITIONS = {**{name: _column_sql(name) for name in FIELD_TYPES}, **_EXTRA_COLUMNS}

_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    {", ".join(_DEFINITIONS.values())},
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_items_title ON items(title);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path or db_path()))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(_SCHEMA)
    _migrate(conn)
    return conn


@contextmanager
def connection(path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    conn = connect(path)
    try:
        yield conn
    finally:
        conn.close()


def _migrate(conn: sqlite3.Connection) -> None:
    present = {row["name"] for row in conn.execute("PRAGMA table_info(items)")}
    added = [name for name in _DEFINITIONS if name not in present]
    with conn:
        conn.execute("DROP INDEX IF EXISTS idx_items_kind")
        for name in OBSOLETE:
            if name in present:
                conn.execute(f"ALTER TABLE items DROP COLUMN {name}")
        for name in added:
            conn.execute(f"ALTER TABLE items ADD COLUMN {_DEFINITIONS[name]}")
        if "decisions" in added:
            for row in conn.execute("SELECT * FROM items").fetchall():
                decisions = _guessed_decisions(dict(row))
                conn.execute("UPDATE items SET decisions = ? WHERE id = ?", (_dump(decisions), row["id"]))


def _guessed_decisions(row: dict[str, Any]) -> dict[str, Decision]:
    """For rows saved before provenance was stored: every saved value counts as spoken."""
    decisions = {
        name: Decision(coerce(name, row[name]), 1.0, "voice")
        for name in FIELD_TYPES
        if name not in {"canonical_title", "transcript", "has_game", "notes", "quantity"}
        and (base_type(name) is bool or row[name] not in (None, ""))
    }
    if row["canonical_title"]:
        decisions["canonical_title"] = Decision(row["canonical_title"], 1.0, "catalog")
    return decisions


def _dump(decisions: dict[str, Decision]) -> str:
    return json.dumps({name: asdict(d) for name, d in decisions.items()}, ensure_ascii=False)


def item_to_row(item: Item) -> dict[str, Any]:
    conf = min((d.conf for name, d in item.decisions.items() if name != "canonical_title"), default=0.0)
    return {
        **{name: getattr(item, name) for name in FIELD_TYPES},
        "confidence": round(conf, 3),
        "needs_review": item.needs_review,
        "decisions": _dump(item.decisions),
    }


def row_to_item(row: dict[str, Any]) -> Item:
    item = Item(**{name: coerce(name, row[name]) for name in FIELD_TYPES})
    item.decisions = {name: Decision(**d) for name, d in json.loads(row["decisions"]).items()}
    return item


def insert(conn: sqlite3.Connection, item: Item) -> int:
    row = item_to_row(item)
    row["created_at"] = row["updated_at"] = _now()
    sql = f"INSERT INTO items ({', '.join(row)}) VALUES ({', '.join('?' for _ in row)})"
    cur = conn.execute(sql, list(row.values()))
    conn.commit()
    return int(cur.lastrowid)


def update(conn: sqlite3.Connection, item_id: int, item: Item) -> None:
    row = {**item_to_row(item), "updated_at": _now()}
    sets = ", ".join(f"{c} = ?" for c in row)
    conn.execute(f"UPDATE items SET {sets} WHERE id = ?", [*row.values(), item_id])
    conn.commit()


def delete(conn: sqlite3.Connection, item_id: int) -> None:
    conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
    conn.commit()


def get(conn: sqlite3.Connection, item_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    return dict(row) if row else None


def list_items(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute("SELECT * FROM items ORDER BY id DESC").fetchall()]


def stats(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute(
        "SELECT COUNT(*) AS games, COALESCE(SUM(needs_review), 0) AS review FROM items"
    ).fetchone()
    return dict(row)


def export_csv(conn: sqlite3.Connection, out: TextIO) -> int:
    rows = list_items(conn)
    fields = ["id", *FIELD_TYPES, *DERIVED, "created_at", "updated_at"]
    writer = csv.DictWriter(out, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return len(rows)
