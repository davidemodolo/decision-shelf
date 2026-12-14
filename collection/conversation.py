"""Hands-free cataloguing: one running draft across many utterances, each classified against it (same, correct, new, clone, next) or taken as a voice command.

Rules decide the clear cases; the decision model is asked one yes/no question only when titles are neither clearly equal nor clearly different.
"""

from __future__ import annotations

import copy
import dataclasses
import functools
import re
import threading
from dataclasses import dataclass
from typing import Any, Callable, Protocol

from rapidfuzz import fuzz

from .decider import Backend, ask_new_item, refine
from .extract import (
    EXPLICIT_SOURCES,
    Decision,
    Item,
    extract_one,
    guess_kind,
    split_segments,
)
from .languages import Language, default_language, resolve_language
from .text import fold
from .titles import resolve, split_brand

ITEM_FIELDS = {f.name for f in dataclasses.fields(Item)}

KEY_FIELDS = {
    "game": ("title", "console", "language", "has_box", "has_manual", "condition_score"),
    "card": ("title", "set_name", "card_number", "language", "variant", "grade"),
}



def item_to_dict(item: Item) -> dict[str, Any]:
    data = dataclasses.asdict(item)
    data.pop("decisions", None)
    data["complete"] = item.complete
    data["display_name"] = item.display_name
    data["needs_review"] = item.needs_review
    data["confidence"] = {k: round(v.conf, 3) for k, v in item.decisions.items()}
    data["source"] = {k: v.source for k, v in item.decisions.items()}
    data["unknown"] = [f for f in KEY_FIELDS.get(item.kind, ()) if f not in item.decisions]
    data["alternatives"] = {
        k: list(dict.fromkeys(c.title for c in v.alternatives))[:4]
        for k, v in item.decisions.items() if v.alternatives
    }
    return data


def summary(item: Item, lang: Language | None = None) -> str:
    texts = (lang or default_language()).summary
    parts = [item.display_name or texts.untitled]
    if item.console:
        parts.append(item.console)
    for name, label in (("has_box", texts.box), ("has_manual", texts.manual), ("sealed", texts.sealed)):
        if name in item.decisions:
            parts.append(f"{label}: {texts.yes if getattr(item, name) else texts.no}")
    return ", ".join(parts)


_ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}


def match_command(text: str, lang: Language | None = None) -> str | None:
    norm = fold(text).strip(" ,.!?")
    if len(norm.split()) > 6:
        return None
    for name, rx in (lang or default_language()).commands:
        if rx.fullmatch(norm):
            return name
    return None


def _numbers(folded: str, lang: Language) -> set[int]:
    out: set[int] = set()
    for tok in re.findall(r"[a-z0-9]+", folded):
        if tok.isdigit():
            out.add(int(tok))
        elif tok in _ROMAN and tok != "i":
            out.add(_ROMAN[tok])
        elif tok in lang.trailing_numbers:
            out.add(lang.trailing_numbers[tok])
    return out


def title_similarity(a: Item, b: Item, lang: Language | None = None) -> float:
    lang = lang or default_language()
    na = fold(f"{a.brand} {a.title}").strip()
    nb = fold(f"{b.brand} {b.title}").strip()
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    # "1" is usually omitted when repeating a title, so it does not count.
    nums_a, nums_b = _numbers(na, lang) - {1}, _numbers(nb, lang) - {1}
    if nums_a != nums_b:
        return 0.3
    if a.canonical_title and a.canonical_title == b.canonical_title:
        return 1.0
    ta = set(re.findall(r"[a-z0-9]+", na)) - {"pokemon"}
    tb = set(re.findall(r"[a-z0-9]+", nb)) - {"pokemon"}
    if ta and tb and (ta <= tb or tb <= ta):
        return 0.9
    return fuzz.token_sort_ratio(na, nb) / 100.0


def title_plausible(patch: Item) -> bool:
    if patch.canonical_title:
        return True
    words = patch.raw_title.split()
    if not words:
        return False
    if any(any(c.isdigit() for c in w) for w in words):
        return True
    # Whisper capitalises every sentence start, so a lone unknown first word is no evidence of a title.
    if len(words) == 1 and fold(patch.transcript).lstrip().startswith(fold(words[0])):
        return False
    # Whisper capitalises proper nouns; a lowercase leftover is usually a descriptive word.
    return any(w[:1].isupper() for w in words)



class Store(Protocol):
    def insert(self, item: Item) -> int: ...
    def update(self, item_id: int, item: Item) -> None: ...
    def delete(self, item_id: int) -> None: ...
    def get(self, item_id: int) -> Item | None: ...


class DbStore:

    def insert(self, item: Item) -> int:
        from . import db
        conn = db.connect()
        try:
            return db.insert(conn, item)
        finally:
            conn.close()

    def update(self, item_id: int, item: Item) -> None:
        from . import db
        conn = db.connect()
        try:
            db.update(conn, item_id, db.item_to_row(item))
        finally:
            conn.close()

    def delete(self, item_id: int) -> None:
        from . import db
        conn = db.connect()
        try:
            db.delete(conn, item_id)
        finally:
            conn.close()

    def get(self, item_id: int) -> Item | None:
        from . import db
        conn = db.connect()
        try:
            row = db.get(conn, item_id)
        finally:
            conn.close()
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



@dataclass
class Step:
    action: str          # same | correct | new | clone | next | start | ignore
    reason: str
    p_new: float | None = None


def _locked(fn):
    @functools.wraps(fn)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return fn(self, *args, **kwargs)
    return wrapper


class Conversation:
    def __init__(
        self,
        store: Store | None = None,
        backend: Backend | None = None,
        on_event: Callable[[dict], None] | None = None,
        language: Language | str | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self.language = resolve_language(language)
        self.store = store or MemoryStore()
        self.backend = backend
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
        if not final:
            self._preview(text)
            return

        command = match_command(text, self.language)
        if command:
            self.command(command)
            return

        trailing = None
        m = self.language.trailing_command_re.search(fold(text))
        if m and len(text.split()) > 2:
            trailing = "save" if m.group("save") else "next"
            text = text[: m.start()].strip()

        steps = self._apply(text, use_model=True)
        self._emit_draft(text, final=True, steps=steps)
        if trailing:
            self.command(trailing)

    @_locked
    def command(self, name: str) -> None:
        if name != "noop":
            self.emit({"type": "command", "name": name})
        if name in {"save", "next"}:
            self.commit(reason="voice")
        elif name == "discard":
            self.discard(reason="voice")
        elif name == "undo":
            self.undo()
        elif name == "reopen":
            self.reopen(self.saved[-1] if self.saved else None)
        self._emit_draft("", final=True, steps=[])

    @_locked
    def commit(self, reason: str = "manual") -> int | None:
        draft = self.draft
        if draft is None:
            return None
        if not draft.has_title:
            if draft.stated():
                self.emit({"type": "discarded", "item": item_to_dict(draft),
                           "reason": "missing_title"})
            self._reset()
            return None
        if self.draft_id is not None:
            item_id = self.draft_id
            self.store.update(item_id, draft)
            updated = True
        else:
            item_id = self.store.insert(draft)
            self.saved.append(item_id)
            updated = False
        self.emit({"type": "saved", "id": item_id, "item": item_to_dict(draft),
                   "reason": reason, "updated": updated})
        self._reset()
        return item_id

    @_locked
    def discard(self, reason: str = "manual") -> None:
        if self.draft is not None:
            self.emit({"type": "discarded", "item": item_to_dict(self.draft), "reason": reason})
        self._reset()

    @_locked
    def undo(self) -> None:
        """Leaves the draft untouched ("scarta" is for that); items already deleted from the UI are skipped."""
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

    @_locked
    def edit(self, changes: dict[str, Any]) -> None:
        if self.draft is None:
            self._start(Item(kind=changes.get("kind") or "game"))
        draft = self.draft
        assert draft is not None
        for name, value in changes.items():
            if name not in ITEM_FIELDS or name in {"decisions", "unknown", "transcript"}:
                continue
            value = _coerce(name, value)
            setattr(draft, name, value)
            if value in (None, "") and name not in {"title"}:
                draft.decisions.pop(name, None)
            else:
                draft.decisions[name] = Decision(value, 1.0, "user")
            if name in {"title", "brand"}:
                self._recanonicalise(draft)
        self._emit_draft("", final=True, steps=[])

    @_locked
    def flush(self, reason: str = "stop") -> None:
        self.commit(reason=reason)
        self._emit_draft("", final=True, steps=[])

    def _apply(self, text: str, use_model: bool) -> list[Step]:
        steps: list[Step] = []
        lang = self.language
        for segment in split_segments(text, lang) or [text]:
            kind = guess_kind(segment, fallback=self.draft.kind if self.draft else "game", lang=lang)
            patch = extract_one(segment, kind, lang)
            _apply_quantity(patch, segment, lang)
            if use_model and self.backend is not None:
                refine(patch, self.backend, lang=lang)
            step = self._classify(patch, segment, use_model=use_model)
            steps.append(step)
            self._execute(step, patch)
        return steps

    def _classify(self, patch: Item, text: str, use_model: bool) -> Step:
        draft = self.draft
        lang = self.language
        norm = fold(text).strip()
        has_info = patch.has_title or bool(patch.stated() - {"title"})

        if not has_info:
            if lang.new_item_re.match(norm) and draft is not None:
                return Step("next", "announces a new item")
            return Step("ignore", "no information")
        if draft is None or not (draft.has_title or draft.stated()):
            return Step("start", "first utterance")
        if draft.kind != patch.kind and patch.has_title:
            return Step("new", "different kind (game/card)")
        if lang.correction_re.match(norm):
            return Step("correct", "explicit correction")

        sim = title_similarity(draft, patch, lang) if patch.has_title and draft.has_title else None

        if lang.clone_re.search(norm) and (sim is None or sim >= 0.85):
            return Step("clone", "another copy of the same game")
        if not patch.has_title:
            return Step("same", "no new title: detail of the draft")
        if not draft.has_title:
            return Step("same", "the draft had no title yet")

        assert sim is not None
        if sim >= 0.85:
            if _console_conflict(draft, patch):
                return Step("clone", "same title, other console")
            return Step("same", f"same title ({sim:.2f})")
        plausible = title_plausible(patch)
        if plausible and (sim < 0.55 or lang.new_item_re.match(norm)):
            return Step("new", f"different title ({sim:.2f})")

        p_new = ask_new_item(self.backend, summary(draft, lang), text, lang) if use_model else None
        if p_new is not None:
            return Step("new" if p_new >= 0.5 else "same", "decision model", p_new)
        if not plausible:
            if "console" in patch.stated() and sim < 0.75:
                return Step("new", f"new title and console ({sim:.2f})")
            return Step("same", "isolated word, probably a detail")
        return Step("new" if sim < 0.75 else "same", f"rules ({sim:.2f})")

    def _execute(self, step: Step, patch: Item) -> None:
        a = step.action
        if a == "ignore":
            return
        if a == "start":
            if self.draft is not None and not self.draft.has_title and self.draft.stated():
                _merge(self.draft, patch, override_title=True)
            else:
                self._start(patch)
        elif a in {"same", "correct"}:
            assert self.draft is not None
            if a == "correct":
                _keep_brand(self.draft, patch, self.language)
            _merge(self.draft, patch, override_title=(a == "correct" or not self.draft.has_title))
        elif a == "new":
            self.commit(reason="new_item")
            self._start(patch)
        elif a == "clone":
            assert self.draft is not None
            base = _identity(self.draft)
            if base.kind == "game" and "console" not in patch.decisions and self.draft.console:
                base.console = self.draft.console
                base.decisions["console"] = copy.deepcopy(self.draft.decisions.get("console")) \
                    or Decision(self.draft.console, 0.72, "catalog")
            self.commit(reason="new_item")
            _merge(base, patch, override_title=False)
            self._start(base)
        elif a == "next":
            self.commit(reason="voice")

    def _preview(self, text: str) -> None:
        saved = (copy.deepcopy(self.draft), self.draft_id, self.uid, list(self.saved))
        emit, store = self.emit, self.store
        pending: list[dict] = []
        self.emit = lambda e: pending.append(e) if e.get("type") == "saved" else None
        self.store = MemoryStore()
        try:
            if match_command(text, self.language):
                steps: list[Step] = []
            else:
                steps = self._apply(text, use_model=False)
            preview = self.draft
            preview_uid = self.uid
        finally:
            self.draft, self.draft_id, self.uid, self.saved = saved
            self.emit, self.store = emit, store
        self.emit({
            "type": "draft",
            "final": False,
            "text": text,
            "uid": preview_uid,
            "draft": item_to_dict(preview) if preview else None,
            "will_save": [e["item"] for e in pending],
            "steps": [s.__dict__ for s in steps],
        })

    def _start(self, item: Item) -> None:
        self.draft = item
        self.draft_id = None
        self.uid += 1

    def _reset(self) -> None:
        self.draft = None
        self.draft_id = None

    def _recanonicalise(self, item: Item) -> None:
        query = f"{item.brand} {item.title}".strip()
        cands = resolve(query, item.console, lang=self.language) if query else []
        if cands and cands[0].score >= 0.78:
            item.canonical_title = cands[0].title
            item.decisions["canonical_title"] = Decision(cands[0].title, 0.9, "catalog")
        else:
            item.canonical_title = ""
            item.decisions.pop("canonical_title", None)

    def _emit_draft(self, text: str, final: bool, steps: list[Step]) -> None:
        self.emit({
            "type": "draft",
            "final": final,
            "text": text,
            "uid": self.uid,
            "reopened_id": self.draft_id,
            "draft": item_to_dict(self.draft) if self.draft else None,
            "will_save": [],
            "steps": [s.__dict__ for s in steps],
        })



def _identity(item: Item) -> Item:
    new = Item(kind=item.kind, brand=item.brand, title=item.title,
               raw_title=item.raw_title, canonical_title=item.canonical_title)
    for name in ("title", "canonical_title"):
        if name in item.decisions:
            new.decisions[name] = copy.deepcopy(item.decisions[name])
    if item.kind == "card":
        for name in ("set_name", "card_number"):
            setattr(new, name, getattr(item, name))
            if name in item.decisions:
                new.decisions[name] = copy.deepcopy(item.decisions[name])
    return new


def _merge(draft: Item, patch: Item, override_title: bool) -> None:
    if patch.has_title and override_title:
        draft.brand, draft.title = patch.brand, patch.title
        draft.raw_title, draft.canonical_title = patch.raw_title, patch.canonical_title
        for name in ("title", "canonical_title"):
            if name in patch.decisions:
                draft.decisions[name] = patch.decisions[name]
            else:
                draft.decisions.pop(name, None)

    for name, dec in patch.decisions.items():
        if name in {"title", "canonical_title"}:
            continue
        attr = "notes" if name == "condition" else name
        if attr not in ITEM_FIELDS:
            continue
        cur = draft.decisions.get(name)
        explicit = dec.source in EXPLICIT_SOURCES
        # inferred values only fill gaps: never over an explicit value or a more confident inference
        if cur is not None and not explicit and (cur.source in EXPLICIT_SOURCES or dec.conf < cur.conf):
            continue
        value = getattr(patch, attr)
        if attr == "notes":
            notes = [n for n in (draft.notes, value) if n]
            value = "; ".join(dict.fromkeys("; ".join(notes).split("; ")))
        setattr(draft, attr, value)
        draft.decisions[name] = dec

    if draft.sealed and "sealed" in patch.decisions:
        draft.has_box = draft.has_manual = True
    if patch.quantity != 1 and "quantity" in patch.decisions:
        draft.quantity = patch.quantity
    if patch.transcript:
        draft.transcript = " · ".join(t for t in (draft.transcript, patch.transcript) if t)


def _console_conflict(draft: Item, patch: Item) -> bool:
    a, b = draft.decisions.get("console"), patch.decisions.get("console")
    return (a is not None and b is not None and a.source in EXPLICIT_SOURCES
            and b.source in EXPLICIT_SOURCES and draft.console != patch.console)


def _keep_brand(draft: Item, patch: Item, lang: Language) -> None:
    """"Pokémon Smeraldo… anzi, Rubino" is Pokémon Rubino, if the catalogue agrees."""
    if not (patch.has_title and draft.brand) or patch.brand:
        return
    cands = resolve(f"{draft.brand} {patch.title}", patch.console or draft.console, lang=lang)
    if not cands or cands[0].score < 0.78:
        return
    patch.brand = draft.brand
    patch.canonical_title = cands[0].title
    patch.decisions["canonical_title"] = Decision(cands[0].title, round(0.55 + 0.4 * cands[0].score, 3), "catalog")


def _apply_quantity(patch: Item, text: str, lang: Language) -> None:
    m = lang.quantity_re.search(fold(text))
    if m:
        n = lang.to_number(m.group(1))
        if n and 1 < n <= 99:
            patch.quantity = int(n)
            patch.decisions["quantity"] = Decision(int(n), 0.9, "rule")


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


__all__ = [
    "Conversation", "DbStore", "MemoryStore", "Step", "item_to_dict",
    "match_command", "split_brand", "title_similarity",
]
