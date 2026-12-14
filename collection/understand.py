"""One sentence -> one request to the decision model -> typed field values, what the sentence is about and any command.

Every choice offers a "not said" answer, so the model never has to invent a value and its top answer is taken.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .decider import Backend
from .item import Item
from .lexicon import CONSOLE_LABELS, EDITIONS, REGIONS

SPAN_MIN = 0.35
NOT_SAID = "not_said"


def _choice(instructions: str, criteria: dict[str, str]) -> dict:
    return {"type": "choice", "instructions": instructions, "criteria": criteria}


def _locate(instructions: str) -> dict:
    return {"type": "locate", "instructions": instructions}


def _yes_no(instructions: str, yes: str, no: str, not_said: str) -> dict:
    return _choice(instructions, {"yes": yes, "no": no, NOT_SAID: not_said})


FIELD_QUESTIONS: dict[str, dict] = {
    "title": _locate("Video game title with its subtitle, without the platform"),
    "notes": _locate("Defects or damage of the item, such as scratches, tears, stains or missing parts"),
    "console": _choice(
        "Which platform is the game for?",
        {**CONSOLE_LABELS, NOT_SAID: "The sentence does not name a platform"},
    ),
    "language": _choice(
        "Which language or region does the speaker explicitly name for the game copy?",
        {**REGIONS, NOT_SAID: (
            "No language or region is named for the game; "
            "the language the sentence itself is spoken in is not the game's language"
        )},
    ),
    "has_box": _yes_no(
        "Is the copy complete, or is the original box or case there?",
        "Yes: the copy is complete (box and manual), sealed, or the box is there",
        "No: the box or case is missing (for example: loose, cartridge only, disc only)",
        "Neither completeness nor the box is mentioned (a condition score says nothing about the box)",
    ),
    "has_manual": _yes_no(
        "Is the copy complete, or is the instruction manual there?",
        "Yes: the copy is complete (box and manual), sealed, or the manual is there",
        "No: the manual is missing",
        "Neither completeness nor the manual is mentioned (a condition score says nothing about the manual)",
    ),
    "has_extras": _yes_no(
        "Are extras included, such as maps, posters, inserts or stickers?",
        "Yes: extras are included",
        "No: the extras are missing",
        "Extras are not mentioned",
    ),
    "sealed": _yes_no(
        "Does the speaker say the game is still sealed in its original wrap?",
        "Yes: the speaker says it is sealed, never opened",
        "No: the speaker says it has been opened",
        "Sealing is not mentioned (a condition score, even 10 out of 10, or a special edition does not mean sealed)",
    ),
    "edition": _choice(
        "Which special edition does the speaker name?",
        {**{e: e for e in EDITIONS}, NOT_SAID: "No special edition is named (a complete copy, with box and manual, is not an edition)"},
    ),
    "condition_score": _choice(
        "Which condition score out of 10 does the speaker give?",
        {**{str(n): f"{n} out of 10" for n in range(1, 11)}, NOT_SAID: "No score is given"},
    ),
    "quantity": _choice(
        "How many copies of this game does the speaker say they have?",
        {**{str(n): f"{n} copies" for n in range(2, 11)}, NOT_SAID: "One copy, or the number is not said"},
    ),
}

ABOUT = {
    "details": (
        "Yes, about the game being described: any detail, even a single word like a platform, "
        "or that the copy is complete or has everything"
    ),
    "new": "Yes, about another game, or the first game when none is being described",
    "copy": "Yes, another copy of the same game (for example on another platform)",
    NOT_SAID: "No: it is a command such as save or discard, noise, or chatter",
}

COMMANDS = {
    "save": "Save the game being described and move on to the next one (for example: save, done, next, next one, go on)",
    "discard": "The speaker wants to throw away the game being described",
    "undo": "The speaker wants to delete the last saved game",
    "reopen": "The speaker wants to reopen the last saved game to change it",
    NOT_SAID: "No command",
}

INTENT_QUESTIONS: dict[str, dict] = {
    "about": _choice("Is the new sentence about a video game, and which one?", ABOUT),
    "command": _choice("Which command does the new sentence give?", COMMANDS),
}


@dataclass
class Reading:
    """What the model understood of one sentence."""

    text: str
    about: str = NOT_SAID
    command: str = NOT_SAID
    fields: dict[str, tuple[Any, float]] = field(default_factory=dict)


def summary(item: Item | None) -> str:
    if item is None or not (item.has_title or item.stated()):
        return "(no game yet)"
    parts = [item.display_name or "(untitled)"]
    if item.console:
        parts.append(CONSOLE_LABELS.get(item.console, item.console))
    for name, label in (("has_box", "box"), ("has_manual", "manual")):
        if name in item.decisions:
            parts.append(f"{label}: {'yes' if getattr(item, name) else 'no'}")
    return ", ".join(parts)


def read(backend: Backend, text: str, draft: Item | None) -> Reading:
    # Two calls, not one batch: the short intent request would be padded to the long one.
    [fields_answers] = backend.ask([{"state": text, "questions": FIELD_QUESTIONS}])
    [intent_answers] = backend.ask([{
        "state": f"Game being described: {summary(draft)}\nNew sentence: {text}", "questions": INTENT_QUESTIONS,
    }])
    reading = Reading(
        text=text,
        about=(intent_answers.get("about") or {}).get("choice") or NOT_SAID,
        command=(intent_answers.get("command") or {}).get("choice") or NOT_SAID,
    )
    for name, raw in fields_answers.items():
        value = _field_value(name, raw)
        if value is not None:
            reading.fields[name] = value
    if reading.about == NOT_SAID:
        # Asked about the sentence alone, the field questions answer even for "save" or noise.
        reading.fields.clear()
    return reading


def _field_value(name: str, raw: dict) -> tuple[Any, float] | None:
    if "spans" in raw:
        return _span_value(name, raw["spans"])
    choice = raw.get("choice")
    if choice in (None, NOT_SAID):
        return None
    conf = round(float(raw.get("confidence") or 0.0), 3)
    if name in {"has_box", "has_manual", "has_extras", "sealed"}:
        return choice == "yes", conf
    if name in {"condition_score", "quantity"}:
        return int(choice), conf
    return choice, conf


def _span_value(name: str, spans: list[dict]) -> tuple[str, float] | None:
    """Locate has no "not said" answer, so a span counts only above :data:`SPAN_MIN`."""
    kept = sorted((s for s in spans if s["text"].strip() and s["score"] >= SPAN_MIN), key=lambda s: -s["score"])
    if not kept:
        return None
    texts = [s["text"].strip(" ,.;:") for s in (kept[:1] if name == "title" else kept)]
    return "; ".join(texts), round(float(kept[0]["score"]), 3)
