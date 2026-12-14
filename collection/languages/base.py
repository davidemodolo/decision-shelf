"""Building blocks of a language pack: everything the app knows about one spoken language."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping

NEVER_MATCHES = re.compile(r"(?!)")


@dataclass(frozen=True)
class Rule:
    """A phrase list mapped to a typed decision on one field; lower ``order`` is consumed first."""

    field: str
    value: Any
    patterns: tuple[str, ...]
    conf: float
    order: int = 5
    also: tuple[tuple[str, Any], ...] = field(default=())

    def __post_init__(self) -> None:
        for p in self.patterns:
            re.compile(p)


@dataclass(frozen=True)
class DeciderTexts:
    """Questions and context sent to the decision model, in the spoken language."""

    card_language: str
    card_set: str
    card_condition: str
    console: str
    game_language: str
    has_box: str
    has_manual: str
    has_extras: str
    sealed: str
    edition: str
    standard_edition: str
    new_item_state: str
    new_item_question: str


@dataclass(frozen=True)
class SummaryTexts:
    """Words of the one-line draft summary that goes into the "new item?" prompt."""

    untitled: str
    box: str
    manual: str
    sealed: str
    yes: str
    no: str


@dataclass(frozen=True, eq=False)
class Language:
    """Hashable by identity, so caches can be keyed on a pack."""

    code: str
    name: str
    whisper_language: str
    whisper_prompt: str
    hallucinations: re.Pattern[str]

    rules: tuple[Rule, ...]
    platform_patterns: Mapping[str, tuple[str, ...]]
    region_labels: Mapping[str, str]
    title_aliases: Mapping[str, tuple[str, str | None, str, str | None]]

    number_words: Mapping[str, int]
    trailing_numbers: Mapping[str, int]
    title_one_word: str
    score_re: re.Pattern[str]
    quantity_re: re.Pattern[str]

    split_re: re.Pattern[str]
    sentence_re: re.Pattern[str]
    stopwords: frozenset[str]
    title_leading_words: frozenset[str]
    apostrophe_prefix_re: re.Pattern[str]
    title_leading_word_anywhere: bool
    title_small_words: frozenset[str]
    console_cue_re: re.Pattern[str]
    language_cue_re: re.Pattern[str]

    commands: tuple[tuple[str, re.Pattern[str]], ...]
    trailing_command_re: re.Pattern[str]
    correction_re: re.Pattern[str]
    new_item_re: re.Pattern[str]
    clone_re: re.Pattern[str]

    card_hint_re: re.Pattern[str]
    card_number_re: re.Pattern[str]
    card_grade_word_re: re.Pattern[str]
    card_set_re: re.Pattern[str]
    card_variants: tuple[tuple[str, str], ...]
    card_conditions: tuple[tuple[str, str], ...]
    card_stopwords: frozenset[str]

    cues: Mapping[str, re.Pattern[str]]
    decider: DeciderTexts
    summary: SummaryTexts

    example_sentence: str
    voice_hints: tuple[str, ...]

    def number_token(self, pattern_num: str = r"\d+(?:[.,]\d+)?") -> str:
        return number_token(self.number_words, pattern_num)

    def to_number(self, token: str) -> float | None:
        token = token.strip()
        if token in self.number_words:
            return float(self.number_words[token])
        try:
            return float(token.replace(",", "."))
        except ValueError:
            return None


def number_token(words: Mapping[str, int], pattern_num: str = r"\d+(?:[.,]\d+)?") -> str:
    """Regex fragment matching a digit or one of the pack's number words."""
    alternatives = "|".join(sorted(words, key=len, reverse=True))
    return rf"(?:{pattern_num}|{alternatives})"
