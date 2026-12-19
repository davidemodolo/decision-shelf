"""The draft item, the provenance of each of its fields and what is assumed before anything is said.

The ``Item`` dataclass is the single definition of the fields: their types drive coercion and the database schema.
"""

from __future__ import annotations

import dataclasses
import os
import typing
from dataclasses import dataclass, field
from typing import Any

#: Who set a field, weakest first: a source never overwrites a stronger one.
SOURCES = ("assumed", "catalog", "voice", "user")

PACKAGING_ENV = "COLLECTION_ASSUMED_PACKAGING"
#: What a new draft takes for granted until the speaker says otherwise.
ASSUMED_PACKAGING: dict[str, tuple[str, ...]] = {
    "complete": ("has_box", "has_manual"),
    "box": ("has_box",),
    "none": (),
}
PACKAGING_LABELS = {"complete": "box + manual", "box": "box only", "none": "nothing"}


class UnknownPackaging(ValueError):
    def __init__(self, value: str) -> None:
        super().__init__(f"unknown assumed packaging {value!r} (available: {', '.join(ASSUMED_PACKAGING)})")


@dataclass
class Decision:
    value: Any
    conf: float
    source: str = "voice"


@dataclass
class Item:
    title: str = ""
    canonical_title: str = ""
    console: str | None = None
    language: str | None = None
    has_game: bool = True
    has_box: bool = False
    has_manual: bool = False
    has_extras: bool = False
    sealed: bool = False
    edition: str = ""
    condition_score: int | None = None
    notes: str = ""
    quantity: int = 1
    transcript: str = ""
    decisions: dict[str, Decision] = field(default_factory=dict)

    @property
    def complete(self) -> bool:
        return self.has_box and self.has_manual

    @property
    def has_title(self) -> bool:
        return bool(self.title.strip())

    def conf(self, name: str) -> float:
        d = self.decisions.get(name)
        return d.conf if d else 0.0

    def set(self, name: str, value: Any, conf: float, source: str = "voice") -> bool:
        """Set a field unless a stronger source already did; returns whether it changed."""
        current = self.decisions.get(name)
        if current is not None and SOURCES.index(current.source) > SOURCES.index(source):
            return False
        setattr(self, name, value)
        self.decisions[name] = Decision(value, conf, source)
        return True

    def forget(self, name: str) -> None:
        """Back to the field's default, as if it had never been said."""
        setattr(self, name, FIELD_DEFAULTS[name])
        self.decisions.pop(name, None)

    def stated(self) -> set[str]:
        """Fields that come from what was said or typed, not from the catalogue or an assumption."""
        return {k for k, d in self.decisions.items() if d.source in {"voice", "user"}}

    @property
    def needs_review(self) -> bool:
        return not self.title or self.conf("title") < 0.6 or self.console is None


#: Field name -> its type (``bool``, ``int``, ``int | None``, ``str``, ``str | None``).
FIELD_TYPES: dict[str, Any] = {
    name: hint for name, hint in typing.get_type_hints(Item).items() if name != "decisions"
}
FIELD_DEFAULTS: dict[str, Any] = {
    f.name: f.default for f in dataclasses.fields(Item) if f.name in FIELD_TYPES
}


def base_type(name: str) -> type:
    """``int`` for ``int | None``: the type a value of the field has when it is set."""
    hint = FIELD_TYPES[name]
    args = [a for a in typing.get_args(hint) if a is not type(None)]
    return args[0] if args else hint


def optional(name: str) -> bool:
    return type(None) in typing.get_args(FIELD_TYPES[name])


def coerce(name: str, value: Any) -> Any:
    """A raw value (from the UI or the database) as the field's type; empty means the field's default."""
    kind = base_type(name)
    if kind is bool:
        return bool(value)
    if value in (None, ""):
        return None if optional(name) else FIELD_DEFAULTS[name]
    if kind is int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return None if optional(name) else FIELD_DEFAULTS[name]
    return str(value)


def resolve_packaging(value: str | None = None) -> str:
    """The given setting, else ``COLLECTION_ASSUMED_PACKAGING``, else "complete"."""
    value = (value or os.environ.get(PACKAGING_ENV) or "complete").strip().lower()
    if value not in ASSUMED_PACKAGING:
        raise UnknownPackaging(value)
    return value


def new_item(packaging: str) -> Item:
    item = Item()
    assume(item, packaging)
    return item


def assume(item: Item, packaging: str) -> None:
    for name in ASSUMED_PACKAGING[packaging]:
        if name not in item.decisions:
            item.set(name, True, 0.5, "assumed")
