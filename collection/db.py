"""SQLite storage. One table for both games and cards (``kind`` discriminator)."""

from __future__ import annotations

import csv
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .item import Decision, Item

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ["COLLECTION_DB"])

COLUMNS: tuple[str, ...] = (
    "kind", "brand", "title", "canonical_title", "console", "language",
    "has_game", "has_box", "has_manual", "has_extras", "sealed", "edition",
    "condition_score", "notes", "quantity",
    "set_name", "card_number", "variant", "grade",
    "transcript", "confidence", "needs_review",
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    kind             TEXT    NOT NULL DEFAULT 'game',
    brand            TEXT    NOT NULL DEFAULT '',
    title            TEXT    NOT NULL DEFAULT '',
    canonical_title  TEXT    NOT NULL DEFAULT '',
    console          TEXT,
    language         TEXT,
    has_game         INTEGER NOT NULL DEFAULT 1,
    has_box          INTEGER NOT NULL DEFAULT 0,
    has_manual       INTEGER NOT NULL DEFAULT 0,
    has_extras       INTEGER NOT NULL DEFAULT 0,
    sealed           INTEGER NOT NULL DEFAULT 0,
    edition          TEXT    NOT NULL DEFAULT '',
    condition_score  INTEGER,
    notes            TEXT    NOT NULL DEFAULT '',
    quantity         INTEGER NOT NULL DEFAULT 1,
    set_name         TEXT    NOT NULL DEFAULT '',
    card_number      TEXT    NOT NULL DEFAULT '',
    variant          TEXT    NOT NULL DEFAULT '',
    grade            TEXT    NOT NULL DEFAULT '',
    transcript       TEXT    NOT NULL DEFAULT '',
    confidence       REAL    NOT NULL DEFAULT 0,
    needs_review     INTEGER NOT NULL DEFAULT 0,
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_items_kind ON items(kind);
CREATE INDEX IF NOT EXISTS idx_items_title ON items(title);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path or DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(_SCHEMA)
    return conn


@contextmanager
def connection(path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    conn = connect(path)
    try:
        yield conn
    finally:
        conn.close()


def item_to_row(item: Item) -> dict[str, Any]:
    conf = min(
        (d.conf for name, d in item.decisions.items()
         if name not in {"canonical_title"}),
        default=0.0,
    )
    return {
        "kind": item.kind,
        "brand": item.brand,
        "title": item.title,
        "canonical_title": item.canonical_title,
        "console": item.console,
        "language": item.language,
        "has_game": int(item.has_game),
        "has_box": int(item.has_box),
        "has_manual": int(item.has_manual),
        "has_extras": int(item.has_extras),
        "sealed": int(item.sealed),
        "edition": item.edition,
        "condition_score": item.condition_score,
        "notes": item.notes,
        "quantity": item.quantity,
        "set_name": item.set_name,
        "card_number": item.card_number,
        "variant": item.variant,
        "grade": item.grade,
        "transcript": item.transcript,
        "confidence": round(conf, 3),
        "needs_review": int(item.needs_review),
    }


_BOOL = ("has_game", "has_box", "has_manual", "has_extras", "sealed")
_TEXT = ("brand", "title", "canonical_title", "edition", "notes", "set_name",
         "card_number", "variant", "grade", "transcript")


def row_to_item(row: dict[str, Any]) -> Item:
    """Rebuild an editable draft from a saved row."""
    item = Item(kind=row.get("kind") or "game")
    for name in _TEXT:
        setattr(item, name, row.get(name) or "")
    item.console = row.get("console") or None
    item.language = row.get("language") or None
    for name in _BOOL:
        setattr(item, name, bool(row.get(name)))
    item.condition_score = row.get("condition_score")
    item.quantity = row.get("quantity") or 1
    # Saved values come back as spoken ones, so the voice can still correct a reopened item.
    for name in ("title", "console", "language", "edition", "condition_score",
                 "set_name", "card_number", "variant", "grade"):
        value = getattr(item, name)
        if value not in (None, ""):
            item.decisions[name] = Decision(value, 1.0, "voice")
    if item.canonical_title:
        item.decisions["canonical_title"] = Decision(item.canonical_title, 1.0, "catalog")
    if item.kind == "game":
        for name in _BOOL:
            item.decisions[name] = Decision(getattr(item, name), 1.0, "voice")
    return item


def insert(conn: sqlite3.Connection, item: Item | dict[str, Any]) -> int:
    row = item_to_row(item) if isinstance(item, Item) else dict(item)
    now = _now()
    row.setdefault("created_at", now)
    row["updated_at"] = now
    cols = [c for c in row if c in COLUMNS or c in {"created_at", "updated_at"}]
    sql = (
        f"INSERT INTO items ({', '.join(cols)}) "
        f"VALUES ({', '.join('?' for _ in cols)})"
    )
    cur = conn.execute(sql, [row[c] for c in cols])
    conn.commit()
    return int(cur.lastrowid)


def update(conn: sqlite3.Connection, item_id: int, changes: dict[str, Any]) -> None:
    allowed = {c: v for c, v in changes.items() if c in COLUMNS}
    if not allowed:
        return
    allowed["updated_at"] = _now()
    sets = ", ".join(f"{c} = ?" for c in allowed)
    conn.execute(f"UPDATE items SET {sets} WHERE id = ?", [*allowed.values(), item_id])
    conn.commit()


def delete(conn: sqlite3.Connection, item_id: int) -> None:
    conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
    conn.commit()


def get(conn: sqlite3.Connection, item_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    return dict(row) if row else None


def list_items(conn: sqlite3.Connection, kind: str | None = None) -> list[dict[str, Any]]:
    if kind:
        rows = conn.execute(
            "SELECT * FROM items WHERE kind = ? ORDER BY id DESC", (kind,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM items ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def stats(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT
          COUNT(*) AS total,
          SUM(CASE WHEN kind = 'game' THEN 1 ELSE 0 END) AS games,
          SUM(CASE WHEN kind = 'card' THEN 1 ELSE 0 END) AS cards,
          SUM(CASE WHEN needs_review = 1 THEN 1 ELSE 0 END) AS review
        FROM items
        """
    ).fetchone()
    return dict(row)


def export_csv(conn: sqlite3.Connection, path: str | Path) -> int:
    rows = list_items(conn)
    fields = ["id", *COLUMNS, "created_at", "updated_at"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
    return len(rows)

