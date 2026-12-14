"""Adapter for a decision model that answers bounded questions with probabilities (default: pplx-decider-flash-v1.3).

Backends are chosen with ``COLLECTION_DECIDER``: ``local``, ``off`` or an HTTP URL.
"""

from __future__ import annotations

import json
import os
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .extract import Item
from .languages import Language, default_language
from .lexicon import CONSOLE_LABELS, EDITIONS, LANGUAGES
from .text import fold

DECIDER_ENV = "COLLECTION_DECIDER"
MODE_ENV = "COLLECTION_DECIDER_MODE"
DEFAULT_MODEL = "pplx-decider-flash-v1.3"
ROOT = Path(__file__).resolve().parent.parent

#: Card conditions, worst to best, matching the ``score`` readout.
CARD_CONDITIONS: tuple[str, ...] = ("PO", "PL", "GD", "LP", "EX", "NM")


class Backend(Protocol):
    name: str

    def decide(self, state: str, questions: dict[str, dict]) -> dict[str, dict]:
        ...


# ── question construction ────────────────────────────────────────────


def _choice(instructions: str, criteria: dict[str, str]) -> dict:
    return {"type": "choice", "instructions": instructions, "criteria": criteria}


def _noul(instructions: str) -> dict:
    return {"type": "noul", "instructions": instructions}


def _score(instructions: str, criteria: list[str]) -> dict:
    return {"type": "score", "instructions": instructions, "criteria": criteria}


CARD_SETS: dict[str, str] = {
    "base set": "Base Set",
    "jungle": "Jungle",
    "fossil": "Fossil",
    "team rocket": "Team Rocket",
    "neo": "Neo Genesis / Discovery",
    "ex": "EX series",
    "diamond & pearl": "Diamond & Pearl",
    "black & white": "Black & White",
    "xy": "XY",
    "sun & moon": "Sun & Moon",
    "sword & shield": "Sword & Shield",
    "scarlet & violet": "Scarlet & Violet",
}


def build_questions(item: Item, threshold: float = 0.85, lang: Language | None = None) -> dict[str, dict]:
    """Ask only what is still uncertain and hinted at; console is asked even without a cue.

    Without a cue in the sentence the model answers its prior and invents values (e.g. `sealed: true` for a bare "Metroid Dread for Switch"), so each field has cue words in the pack.
    """
    lang = lang or default_language()
    texts, cues = lang.decider, lang.cues
    q: dict[str, dict] = {}
    text = fold(item.transcript)

    if item.kind == "card":
        if item.conf("language") < threshold and cues["language"].search(text):
            q["language"] = _choice(texts.card_language, lang.region_labels)
        if item.conf("set_name") < threshold and item.set_name:
            q["set_name"] = _choice(texts.card_set, CARD_SETS)
        if item.conf("condition") < threshold and not item.grade and cues["card_condition"].search(text):
            q["condition"] = _score(
                texts.card_condition,
                [
                    "poor (PO)", "played (PL)", "good (GD)",
                    "light play (LP)", "excellent (EX)", "near mint (NM)",
                ],
            )
        return q

    if item.has_title and item.conf("console") < 0.75:
        platforms = _platforms(item)
        labels = {c: CONSOLE_LABELS[c] for c in platforms if c in CONSOLE_LABELS} if len(platforms) > 1 else {}
        q["console"] = _choice(texts.console, labels or CONSOLE_LABELS)
    if item.conf("language") < threshold and cues["language"].search(text):
        q["language"] = _choice(texts.game_language, lang.region_labels)
    for field, qid, question in (
        ("has_box", "box", texts.has_box),
        ("has_manual", "manual", texts.has_manual),
        ("has_extras", "extras", texts.has_extras),
        ("sealed", "sealed", texts.sealed),
    ):
        if item.conf(field) < threshold and cues[qid].search(text):
            q[qid] = _noul(question)
    if item.conf("edition") < threshold and cues["edition"].search(text):
        q["edition"] = _choice(
            texts.edition,
            {**{e: e for e in EDITIONS}, "standard": texts.standard_edition},
        )
    return q


def _platforms(item: Item) -> list[str]:
    from .titles import consoles_of  # noqa: PLC0415
    dec = item.decisions.get("canonical_title")
    if not item.canonical_title or dec is None:
        return []
    return consoles_of(item.canonical_title, dec.alternatives)


# ── answer parsing ───────────────────────────────────────────────────
# Answer shapes (v1.3): choice {"choice", "probabilities", "confidence"}, noul {"noul": P(true) as float}, score {"score", "legend", "confidence"}.


@dataclass
class Parsed:
    value: Any
    conf: float
    meta: dict[str, Any]


def _confidence(raw: dict, probs: dict) -> float:
    for key in ("confidence", "prob", "probability"):
        value = raw.get(key)
        if isinstance(value, (int, float)):
            return float(value)
    if probs:
        try:
            return float(max(probs.values()))
        except (TypeError, ValueError):
            pass
    return 0.7


def parse_answer(raw: dict) -> Parsed | None:
    if not isinstance(raw, dict):
        return None
    kind = raw.get("type")
    probs = raw.get("probabilities") or {}

    if kind == "choice" or "choice" in raw:
        value = raw.get("choice")
        conf = _confidence(raw, probs)
        return Parsed(value, conf, {"probabilities": probs})

    if kind == "noul" or "noul" in raw:
        p = raw.get("noul")
        if isinstance(p, bool):
            return Parsed(p, 0.95, {"p_true": float(p)})
        if isinstance(p, (int, float)):
            p = float(p)
            return Parsed(p >= 0.5, max(p, 1.0 - p), {"p_true": p})
        return None

    if kind == "score" or "score" in raw:
        score = raw.get("score")
        legend = raw.get("legend") or {}
        conf = _confidence(raw, probs)
        return Parsed(score, conf, {"n": len(legend) or len(probs), "legend": legend})

    # legacy / lenient fallback
    for key in ("value", "answer", "label"):
        if key in raw:
            conf = raw.get("prob", raw.get("probability", raw.get("confidence", 0.7)))
            return Parsed(raw[key], float(conf), {})
    return None


# ── backends ─────────────────────────────────────────────────────────


@dataclass
class NullBackend:
    name: str = "off"

    def decide(self, state: str, questions: dict[str, dict]) -> dict[str, dict]:
        return {}


class HttpBackend:
    def __init__(self, url: str, timeout: float = 5.0) -> None:
        self.url = url.rstrip("/")
        self.timeout = timeout
        self.name = f"http:{self.url}"

    def decide(self, state: str, questions: dict[str, dict]) -> dict[str, dict]:
        if not questions:
            return {}
        payload = json.dumps({"state": state, "questions": questions}).encode()
        req = urllib.request.Request(
            f"{self.url}/v1/systemone",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode())
        except (urllib.error.URLError, TimeoutError, OSError):
            return {}
        return data.get("answers", {})


def resolve_checkpoint(name: str) -> str:
    """Prefer a local copy under ./models, else the HF repo id."""
    candidate = ROOT / "models" / name
    if candidate.is_dir():
        return str(candidate)
    return name


class LocalBackend:
    """Runs pplx-decider in-process (CUDA)."""

    def __init__(self, model: str = DEFAULT_MODEL, mode: str | None = None) -> None:
        from pplx_decider import Decider  # type: ignore  # noqa: PLC0415

        path = resolve_checkpoint(model)
        self.mode = mode or os.environ.get(MODE_ENV, "isolated")
        self._decider = Decider.from_pretrained(path, device="cuda", mode=self.mode)
        self.name = f"pplx:{model}:{self.mode}"

    def decide(self, state: str, questions: dict[str, dict]) -> dict[str, dict]:
        if not questions:
            return {}
        try:
            response = self._decider.decide({"state": state, "questions": questions})
        except Exception:  # noqa: BLE001
            return {}
        return response.get("answers", response)


class LazyBackend:
    """Load the model on first use (or in a background thread) instead of at import."""

    def __init__(self, factory) -> None:
        self._factory = factory
        self._backend: Backend | None = None
        self._lock = threading.Lock()

    def _get(self) -> Backend:
        if self._backend is None:
            with self._lock:
                if self._backend is None:
                    self._backend = self._factory()
        return self._backend

    @property
    def name(self) -> str:
        return self._backend.name if self._backend else "loading…"

    @property
    def ready(self) -> bool:
        return self._backend is not None

    def warm(self) -> None:
        backend = self._get()
        try:  # first forward pass compiles kernels: do it once, off the hot path
            backend.decide("", {"warmup": {"type": "noul", "instructions": "Is this a warmup?"}})
        except Exception:  # noqa: BLE001
            pass

    def decide(self, state: str, questions: dict[str, dict]) -> dict[str, dict]:
        return self._get().decide(state, questions)


def _module_available() -> bool:
    try:
        import pplx_decider  # noqa: F401, PLC0415
        return True
    except Exception:  # noqa: BLE001
        return False


def get_backend(auto: bool = False) -> Backend:
    setting = os.environ.get(DECIDER_ENV, "").strip()
    if setting.lower() in {"off", "none", "0", "false"}:
        return NullBackend()
    if setting.startswith("http"):
        return HttpBackend(setting)
    want_local = setting.lower() in {"local", "auto"} or (auto and not setting)
    if want_local and _module_available():
        model = os.environ.get("COLLECTION_DECIDER_MODEL", DEFAULT_MODEL)
        has_local = (ROOT / "models" / model).is_dir()
        if has_local or setting.lower() in {"local", "auto"}:
            try:
                return LocalBackend(model)
            except Exception:  # noqa: BLE001
                return NullBackend()
    return NullBackend()


# ── refinement ───────────────────────────────────────────────────────

MIN_ACCEPT = 0.55
REVIEW = 0.80


def refine(item: Item, backend: Backend, threshold: float = 0.85, lang: Language | None = None) -> Item:
    """Apply decision-model answers to the fields the rules left uncertain."""
    questions = build_questions(item, threshold, lang)
    if not questions:
        return item

    answers = backend.decide(item.transcript, questions)
    if not answers:
        return item

    for qid, raw in answers.items():
        parsed = parse_answer(raw)
        if parsed is None or parsed.value is None or parsed.conf < MIN_ACCEPT:
            continue
        value, prob = parsed.value, parsed.conf

        if qid == "console":
            if value in CONSOLE_LABELS and item.conf("console") < prob:
                item.console = value
                item.set("console", value, prob, backend.name)
        elif qid == "language":
            if value in LANGUAGES and item.conf("language") < prob:
                item.language = value
                item.set("language", value, prob, backend.name)
        elif qid in {"box", "manual", "extras", "sealed"}:
            field = {"box": "has_box", "manual": "has_manual",
                     "extras": "has_extras", "sealed": "sealed"}[qid]
            if item.conf(field) < prob:
                setattr(item, field, bool(value))
                item.set(field, bool(value), prob, backend.name)
                if field == "sealed" and value:
                    item.has_box = item.has_manual = True
        elif qid == "edition":
            if value in EDITIONS and item.conf("edition") < prob:
                item.edition = value
                item.set("edition", value, prob, backend.name)
        elif qid == "set_name":
            if value in CARD_SETS.values() and item.conf("set_name") < prob:
                item.set_name = value
                item.set("set_name", value, prob, backend.name)
        elif qid == "condition" and item.kind == "card":
            idx = _index_of(value, parsed.meta)
            if idx is not None and 0 <= idx < len(CARD_CONDITIONS):
                label = CARD_CONDITIONS[idx]
                item.notes = label
                item.set("condition", label, prob, backend.name)

    return item


# ── item boundary ────────────────────────────────────────────────────


def ask_new_item(
    backend: Backend | None, draft_summary: str, text: str, lang: Language | None = None,
) -> float | None:
    """P(the new sentence is about a different object than the draft), or ``None`` without a model."""
    if backend is None or getattr(backend, "name", "off") in {"off", "loading…"}:
        return None
    texts = (lang or default_language()).decider
    state = texts.new_item_state.format(summary=draft_summary, text=text)
    question = {"new_item": {"type": "noul", "instructions": texts.new_item_question}}
    try:
        answers = backend.decide(state, question)
    except Exception:  # noqa: BLE001
        return None
    parsed = parse_answer(answers.get("new_item", {})) if answers else None
    if parsed is None:
        return None
    return float(parsed.meta.get("p_true", 1.0 if parsed.value else 0.0))


def _index_of(value: Any, meta: dict[str, Any]) -> int | None:
    """The ``score`` readout is an expected level (0..n-1), possibly fractional."""
    n = meta.get("n") or 0
    if isinstance(value, (int, float)):
        idx = int(round(float(value)))
        if n:
            idx = max(0, min(n - 1, idx))
        return idx
    if isinstance(value, str):
        if value in CARD_CONDITIONS:
            return CARD_CONDITIONS.index(value)
        digits = "".join(ch for ch in value if ch.isdigit())
        if digits:
            return int(digits)
    return None
