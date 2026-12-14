"""The draft item and the provenance of each of its fields."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: Who set a field, weakest first: a source never overwrites a stronger one.
SOURCES = ("catalog", "voice", "user")

@dataclass
class Decision:
    value: Any
    conf: float
    source: str = "voice"


@dataclass
class Item:
    kind: str = "game"  # "game" | "card" (cards: schema only, no extraction yet)
    brand: str = ""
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
    set_name: str = ""
    card_number: str = ""
    variant: str = ""
    grade: str = ""
    transcript: str = ""
    decisions: dict[str, Decision] = field(default_factory=dict)

    @property
    def complete(self) -> bool:
        return self.has_box and self.has_manual

    @property
    def display_name(self) -> str:
        return f"{self.brand} {self.title}".strip()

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

    def stated(self) -> set[str]:
        """Fields that come from what was said or typed, not from the catalogue."""
        return {k for k, d in self.decisions.items() if d.source != "catalog"}

    @property
    def needs_review(self) -> bool:
        return not self.title or self.conf("title") < 0.6 or (self.kind == "game" and self.console is None)

