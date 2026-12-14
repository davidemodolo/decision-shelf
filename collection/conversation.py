"""Hands-free cataloguing: one running draft across many sentences.

The decision model reads each sentence (see :mod:`collection.understand`); this module only applies what it understood.
"""

from __future__ import annotations

import copy
import dataclasses
import functools
import threading
from typing import Any, Callable, Protocol

from . import titles
from .decider import Backend
from .item import Item, assume, new_item, resolve_packaging
from .understand import NOT_SAID, Reading, read

ITEM_FIELDS = {f.name for f in dataclasses.fields(Item)} - {"decisions", "transcript", "kind"}
KEY_FIELDS = ("title", "console", "language", "has_box", "has_manual", "condition_score")


def item_to_dict(item: Item) -> dict[str, Any]:
    data = dataclasses.asdict(item)
    data.pop("decisions", None)
    data["complete"] = item.complete
    data["display_name"] = item.display_name
    data["needs_review"] = item.needs_review
    data["confidence"] = {k: round(v.conf, 3) for k, v in item.decisions.items()}
    data["source"] = {k: v.source for k, v in item.decisions.items()}
    data["unknown"] = [f for f in KEY_FIELDS if f not in item.decisions]
    return data


class Store(Protocol):
    def insert(self, item: Item) -> int: ...
    def update(self, item_id: int, item: Item) -> None: ...
    def delete(self, item_id: int) -> None: ...
    def get(self, item_id: int) -> Item | None: ...


class DbStore:
    def insert(self, item: Item) -> int:
        from . import db
        with db.connection() as conn:
            return db.insert(conn, item)

    def update(self, item_id: int, item: Item) -> None:
        from . import db
        with db.connection() as conn:
            db.update(conn, item_id, db.item_to_row(item))

    def delete(self, item_id: int) -> None:
        from . import db
        with db.connection() as conn:
            db.delete(conn, item_id)

    def get(self, item_id: int) -> Item | None:
        from . import db
        with db.connection() as conn:
            row = db.get(conn, item_id)
        return db.row_to_item(row) if row else None


class MemoryStore:
    def __init__(self) -> None:
        self.items: dict[int, Item] = {}
        self._next = 1

    def insert(self, item: Item) -> int:
        item_id, self._next = self._next, self._next + 1
        self.items[item_id] = copy.deepcopy(item)
        return item_id

    def update(self, item_id: int, item: Item) -> None:
        self.items[item_id] = copy.deepcopy(item)

    def delete(self, item_id: int) -> None:
        self.items.pop(item_id, None)

    def get(self, item_id: int) -> Item | None:
        item = self.items.get(item_id)
        return copy.deepcopy(item) if item else None


def _locked(fn):
    @functools.wraps(fn)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return fn(self, *args, **kwargs)
    return wrapper


def _is_empty(item: Item | None) -> bool:
    return item is None or not (item.has_title or item.stated())


def _identity(item: Item) -> Item:
    """The same game, as the start of another copy."""
    copy_ = Item(kind=item.kind, brand=item.brand)
    for name in ("title", "canonical_title"):
        if name in item.decisions:
            dec = item.decisions[name]
            copy_.set(name, dec.value, dec.conf, dec.source)
    return copy_


def _advance(draft: Item | None, reading: Reading, packaging: str) -> tuple[Item | None, Item | None]:
    """The draft after this sentence, and the draft it closes (to be saved), if any."""
    if reading.about == NOT_SAID:
        return draft, None
    closed = None
    if reading.about in {"new", "copy"} and not _is_empty(draft):
        closed = draft
        draft = _identity(draft) if reading.about == "copy" else Item()
    elif draft is not None:
        draft = copy.deepcopy(draft)
    draft = draft or Item()
    assume(draft, packaging)
    for name, (value, conf) in reading.fields.items():
        draft.set(name, value, conf, "voice")
    draft.transcript = " · ".join(t for t in (draft.transcript, reading.text) if t)
    return draft, closed


class Conversation:
    def __init__(
        self,
        backend: Backend,
        store: Store | None = None,
        on_event: Callable[[dict], None] | None = None,
        assumed_packaging: str | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self.packaging = resolve_packaging(assumed_packaging)
        self.backend = backend
        self.store = store or MemoryStore()
        self.emit = on_event or (lambda _e: None)
        self.draft: Item | None = None
        self.draft_id: int | None = None   # set when a saved item was reopened
        self.uid = 0
        self.saved: list[int] = []          # ids saved in this session, oldest first

    @_locked
    def hear(self, text: str, final: bool = True) -> None:
        text = (text or "").strip()
        if not text:
            return
        reading = read(self.backend, text, self.draft)
        if not final:
            self._preview(reading)
            return
        draft, closed = _advance(self.draft, reading, self.packaging)
        if closed is not None:
            self._save(closed, reason="new_item")
            self._start(draft)
        elif draft is not self.draft:
            if self.draft is None:
                self._start(draft)
            else:
                self.draft = draft
        if self.draft is not None and "title" in reading.fields:
            self._recanonicalise(self.draft)
        self._emit_draft(text, final=True, reading=reading)
        if reading.command != NOT_SAID:
            self.command(reading.command)

    @_locked
    def command(self, name: str) -> None:
        self.emit({"type": "command", "name": name})
        if name == "save":
            self.commit(reason="voice")
        elif name == "discard":
            self.discard(reason="voice")
        elif name == "undo":
            self.undo()
        elif name == "reopen":
            self.reopen(self.saved[-1] if self.saved else None)
        self._emit_draft("", final=True)

    @_locked
    def commit(self, reason: str = "manual") -> int | None:
        draft = self.draft
        item_id = self._save(draft, reason) if draft is not None else None
        self._reset()
        return item_id

    @_locked
    def discard(self, reason: str = "manual") -> None:
        if self.draft is not None:
            self.emit({"type": "discarded", "item": item_to_dict(self.draft), "reason": reason})
        self._reset()

    @_locked
    def undo(self) -> None:
        """Deletes the last saved item; items already deleted from the UI are skipped."""
        while self.saved:
            item_id = self.saved.pop()
            if self.store.get(item_id) is None:
                continue
            self.store.delete(item_id)
            if self.draft_id == item_id:
                self._reset()
            self.emit({"type": "deleted", "id": item_id})
            return

    @_locked
    def reopen(self, item_id: int | None) -> None:
        if item_id is None:
            return
        item = self.store.get(item_id)
        if item is None:
            return
        if self.draft is not None and self.draft_id != item_id:
            self.commit(reason="reopen")
        self.draft, self.draft_id = item, item_id
        self.uid += 1
        self.emit({"type": "reopened", "id": item_id})
        self._emit_draft("", final=True)

    @_locked
    def edit(self, changes: dict[str, Any]) -> None:
        if self.draft is None:
            self._start(new_item(self.packaging))
        draft = self.draft
        assert draft is not None
        for name, value in changes.items():
            if name not in ITEM_FIELDS:
                continue
            value = _coerce(name, value)
            if value in (None, "") and name != "title":
                setattr(draft, name, value)
                draft.decisions.pop(name, None)
            else:
                draft.set(name, value, 1.0, "user")
        if "title" in changes:
            self._recanonicalise(draft)
        self._emit_draft("", final=True)

    @_locked
    def flush(self, reason: str = "stop") -> None:
        self.commit(reason=reason)
        self._emit_draft("", final=True)

    def _save(self, draft: Item, reason: str) -> int | None:
        if not draft.has_title:
            if draft.stated():
                self.emit({"type": "discarded", "item": item_to_dict(draft), "reason": "missing_title"})
            return None
        if self.draft_id is not None and draft is self.draft:
            item_id, updated = self.draft_id, True
            self.store.update(item_id, draft)
        else:
            item_id, updated = self.store.insert(draft), False
            self.saved.append(item_id)
        self.emit({"type": "saved", "id": item_id, "item": item_to_dict(draft), "reason": reason, "updated": updated})
        return item_id

    def _preview(self, reading: Reading) -> None:
        draft, closed = _advance(copy.deepcopy(self.draft), reading, self.packaging)
        self.emit({
            "type": "draft",
            "final": False,
            "text": reading.text,
            "uid": self.uid + (1 if closed is not None else 0),
            "draft": item_to_dict(draft) if draft else None,
            "will_save": [item_to_dict(closed)] if closed is not None and closed.has_title else [],
            "reading": _reading_dict(reading),
        })

    def _start(self, item: Item | None) -> None:
        self.draft = item
        self.draft_id = None
        self.uid += 1

    def _reset(self) -> None:
        self.draft = None
        self.draft_id = None

    def _recanonicalise(self, item: Item) -> None:
        found = titles.match(self.backend, item.title, item.console) if item.has_title else None
        if found is None:
            for name in ("canonical_title", "console"):
                if item.decisions.get(name) and item.decisions[name].source == "catalog":
                    del item.decisions[name]
                    setattr(item, name, "" if name == "canonical_title" else None)
            return
        item.set("canonical_title", found.title, found.conf, "catalog")
        if found.console:
            item.set("console", found.console, found.conf, "catalog")

    def _emit_draft(self, text: str, final: bool, reading: Reading | None = None) -> None:
        self.emit({
            "type": "draft",
            "final": final,
            "text": text,
            "uid": self.uid,
            "reopened_id": self.draft_id,
            "draft": item_to_dict(self.draft) if self.draft else None,
            "will_save": [],
            "reading": _reading_dict(reading) if reading else None,
        })


def _reading_dict(reading: Reading) -> dict[str, Any]:
    return {"about": reading.about, "command": reading.command,
            "fields": {k: {"value": v, "conf": c} for k, (v, c) in reading.fields.items()}}


def _coerce(name: str, value: Any) -> Any:
    if name in {"has_game", "has_box", "has_manual", "has_extras", "sealed"}:
        return bool(value)
    if name in {"condition_score", "quantity"}:
        try:
            return int(value) if value not in (None, "") else None
        except (TypeError, ValueError):
            return None
    if name in {"console", "language"}:
        return value or None
    return "" if value is None else str(value)


__all__ = ["Conversation", "DbStore", "MemoryStore", "item_to_dict"]
