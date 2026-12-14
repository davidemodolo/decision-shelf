"""Deterministic decision layer: spoken text (in a language pack) -> typed draft items.

Every field is resolved to a :class:`Decision` with a confidence, so the caller can apply it or ask the user.
The decider model runs afterwards only for still ambiguous fields (see :mod:`collection.decider`).
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from .languages import Language, default_language
from .lexicon import iter_rules
from .text import collapse, fold, mask, title_case
from .titles import consoles_of, resolve, split_brand

#: decision sources that come from what the user actually said (vs. inferred)
EXPLICIT_SOURCES = frozenset({"rule", "numeric", "spoken", "user"})


@dataclass
class Decision:
    value: Any
    conf: float
    source: str = "rule"
    pos: int = 0
    alternatives: list["Decision"] = field(default_factory=list)


@dataclass
class Item:
    kind: str = "game"  # "game" | "card"
    brand: str = ""
    title: str = ""
    raw_title: str = ""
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
    # cards only
    set_name: str = ""
    card_number: str = ""
    variant: str = ""
    grade: str = ""
    # bookkeeping
    transcript: str = ""
    decisions: dict[str, Decision] = field(default_factory=dict)
    unknown: list[str] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return self.has_box and self.has_manual

    @property
    def display_name(self) -> str:
        return f"{self.brand} {self.title}".strip() or self.raw_title

    def conf(self, name: str) -> float:
        d = self.decisions.get(name)
        return d.conf if d else 0.0

    def set(self, name: str, value: Any, conf: float, source: str = "rule") -> None:
        self.decisions[name] = Decision(value, conf, source)

    @property
    def has_title(self) -> bool:
        return bool(self.title.strip())

    def stated(self) -> set[str]:
        """Fields the user explicitly talked about (not inferred)."""
        return {k for k, d in self.decisions.items() if d.source in EXPLICIT_SOURCES or d.source.startswith("pplx")}

    @property
    def needs_review(self) -> bool:
        return (
            not self.title
            or self.conf("title") < 0.6
            or (self.kind == "game" and self.console is None)
        )


def _overlaps(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


# ── field resolution helpers ─────────────────────────────────────────


def _pick_console(entries: list[Decision], norm: str, lang: Language) -> Decision | None:
    if not entries:
        return None
    best: Decision | None = None
    best_score = -1.0
    for d in entries:
        score = d.conf
        prefix = norm[max(0, d.pos - 16): d.pos]
        if lang.console_cue_re.search(prefix):
            score += 0.06
        if score > best_score or (score == best_score and best and d.pos > best.pos):
            best_score, best = score, d
    return best


def _pick_language(entries: list[Decision], norm: str, lang: Language) -> Decision | None:
    if not entries:
        return None
    best, best_score = None, -1.0
    for d in entries:
        score = d.conf
        prefix = norm[max(0, d.pos - 10): d.pos]
        if lang.language_cue_re.search(prefix):
            score += 0.05
        if score > best_score:
            best_score, best = score, d
    return best


def _pick_last(entries: list[Decision]) -> Decision | None:
    if not entries:
        return None
    return max(entries, key=lambda d: (d.conf, d.pos))


# ── title span ───────────────────────────────────────────────────────

_CHUNK_SPLIT = re.compile(r"\x00+|[,;!?]|\.(?=\s|$)")
_TOKEN = re.compile(r"[\w'&+\-:/.]+")


def _is_stop(token: str, lang: Language) -> bool:
    t = fold(token).strip("'.:-")
    return not t or t in lang.stopwords


def _meaningful(token: str, lang: Language) -> bool:
    t = fold(token).strip("'.:-")
    t = lang.apostrophe_prefix_re.sub("", t)
    return len(t) >= 2 and any(c.isalpha() for c in t) and t not in lang.stopwords


def _trim(tokens: list[str], at_utterance_start: bool, lang: Language) -> list[str]:
    toks = list(tokens)
    prefix = lang.apostrophe_prefix_re
    while toks:
        head = toks[0]
        # keep a capitalised leading word of a title ("Il Signore degli Anelli ...", "The Last of Us")
        if ((at_utterance_start or lang.title_leading_word_anywhere)
                and fold(head) in lang.title_leading_words and head[:1].isupper()
                and len(toks) > 1 and toks[1][:1].isupper()):
            break
        if prefix.match(head):
            rest = prefix.sub("", head)
            if rest and not _is_stop(rest, lang):
                toks[0] = rest
                break
            toks.pop(0)
            continue
        if _is_stop(head, lang):
            toks.pop(0)
            continue
        break
    while toks and (_is_stop(toks[-1], lang) or prefix.fullmatch(toks[-1] or "")):
        toks.pop()
    return toks


def title_span(
    text: str,
    spans: list[tuple[int, int]],
    extra_stop: set[str] | None = None,
    lang: Language | None = None,
) -> str:
    """The first chunk of unmatched words that looks like a name.

    Rule matches are masked out; what remains is split into chunks at masks and
    punctuation, filler words are trimmed from the chunk *edges* only, and the
    first chunk that still holds a meaningful word is the title.
    """
    lang = lang or default_language()
    masked = mask(text, spans)
    pos = 0
    for raw in _CHUNK_SPLIT.split(masked):
        start = masked.find(raw, pos) if raw else pos
        pos = start + len(raw)
        tokens = _TOKEN.findall(raw)
        if extra_stop:
            tokens = [t for t in tokens if fold(t) not in extra_stop]
        at_start = not text[:max(0, start)].strip(" ,.;\x00")
        # "Kingdom Hearts uno" -> "Kingdom Hearts 1" (before "uno" is trimmed)
        if len(tokens) > 1 and fold(tokens[-1]) == lang.title_one_word and _meaningful(tokens[-2], lang):
            tokens[-1] = "1"
        tokens = _trim(tokens, at_start, lang)
        if any(_meaningful(t, lang) for t in tokens):
            # "Final Fantasy sette" -> "Final Fantasy 7"
            if len(tokens) > 1 and fold(tokens[-1]) in lang.trailing_numbers:
                tokens[-1] = str(lang.trailing_numbers[fold(tokens[-1])])
            return collapse(" ".join(tokens))
    return ""


def mentions_console(text: str, lang: Language | None = None) -> bool:
    norm = fold(text)
    return any(rule.field == "console" and rx.search(norm) for rule, rx in iter_rules(lang))


# ── game extraction ──────────────────────────────────────────────────


def extract_game(text: str, lang: Language | None = None) -> Item:
    lang = lang or default_language()
    norm = fold(text)
    spans: list[tuple[int, int]] = []
    found: dict[str, list[Decision]] = defaultdict(list)

    for rule, rx in iter_rules(lang):
        for m in rx.finditer(norm):
            span = m.span()
            if span[1] <= span[0] or any(_overlaps(span, s) for s in spans):
                continue
            spans.append(span)
            found[rule.field].append(Decision(rule.value, rule.conf, "rule", m.start()))
            for fname, fvalue in rule.also:
                found[fname].append(
                    Decision(fvalue, round(rule.conf * 0.98, 3), "rule", m.start())
                )

    item = Item(kind="game", transcript=text.strip())

    # numeric condition, e.g. "8 su 10" / "voto 7,5" / "direi un 7"
    masked = mask(norm, spans)
    numeric_score: float | None = None
    for m in lang.score_re.finditer(masked):
        value = lang.to_number(m.group(1) or m.group(2) or m.group(3) or "")
        if value is not None and 0 < value <= 10:
            numeric_score = value
            spans.append(m.span())

    # ---- title -------------------------------------------------------
    raw_title = title_span(text, spans, lang=lang)
    item.raw_title = raw_title

    console_dec = _pick_console(found.get("console", []), norm, lang)
    console = console_dec.value if console_dec else None

    candidates = resolve(raw_title, console, limit=12, lang=lang) if raw_title else []
    title_conf = 0.0
    if raw_title:
        # what the user actually said, cleaned up -> becomes the item title
        item.title = title_case(raw_title, lang)
        title_conf = 0.62
        item.decisions["title"] = Decision(
            item.title, title_conf, "spoken", alternatives=candidates[:4]
        )
        # best catalogue (English) equivalent, kept next to the spoken title
        if candidates and candidates[0].score >= 0.78:
            best = candidates[0]
            title_conf = 0.62 + 0.3 * (best.score - 0.78) / 0.22
            item.canonical_title = best.title
            item.decisions["canonical_title"] = Decision(
                best.title, round(0.55 + 0.4 * best.score, 3), "catalog",
                alternatives=candidates,
            )
            # the catalogue settles the console only for single-platform games;
            # otherwise the model chooses among the platforms it exists on
            platforms = consoles_of(best.title, candidates)
            if console is None and len(platforms) == 1:
                console = platforms[0]
                item.decisions["console"] = Decision(console, 0.72, "catalog")
    else:
        item.unknown.append("title")

    item.brand, item.title = split_brand(item.title)
    item.console = console
    if console:
        item.set("console", console, console_dec.conf if console_dec else 0.72,
                 "rule" if console_dec else "catalog")
    else:
        item.unknown.append("console")

    # ---- language ----------------------------------------------------
    lang_dec = _pick_language(found.get("language", []), norm, lang)
    if lang_dec:
        item.language = lang_dec.value
        item.set("language", lang_dec.value, lang_dec.conf)

    # ---- editions ----------------------------------------------------
    ed_dec = _pick_last(found.get("edition", []))
    if ed_dec:
        item.edition = ed_dec.value
        item.set("edition", ed_dec.value, ed_dec.conf)

    # ---- packaging booleans -----------------------------------------
    for fname in ("has_game", "has_box", "has_manual", "has_extras", "sealed"):
        dec = _pick_last(found.get(fname, []))
        if dec is not None:
            setattr(item, fname, bool(dec.value))
            item.set(fname, bool(dec.value), dec.conf)

    if item.sealed:
        item.has_box = item.has_manual = True
        item.has_game = True

    # ---- condition ---------------------------------------------------
    score_dec = _pick_last(found.get("condition_score", []))
    if numeric_score is not None:
        item.condition_score = max(1, min(10, int(round(numeric_score))))
        item.set("condition_score", item.condition_score, 0.94, "numeric")
    elif score_dec is not None:
        item.condition_score = int(score_dec.value)
        item.set("condition_score", item.condition_score, score_dec.conf)

    notes = [d.value for d in found.get("notes", []) if d.value]
    item.notes = "; ".join(dict.fromkeys(notes))
    if item.notes:
        item.set("notes", item.notes, 0.85)

    title_dec = item.decisions.get("title")
    if title_dec is not None:
        item.decisions["title"] = Decision(
            item.title, round(title_conf, 3), "spoken", alternatives=title_dec.alternatives
        )
    if item.canonical_title:
        prev = item.decisions["canonical_title"]
        item.decisions["canonical_title"] = Decision(
            item.canonical_title, prev.conf, "catalog", alternatives=prev.alternatives)
    return item


# ── card extraction ──────────────────────────────────────────────────

CARD_GRADE_RE = re.compile(r"\b(psa|bgs|cgc)\s*(\d{1,2}(?:[.,]\d)?)\b")


def _first_group(m: re.Match[str]) -> str:
    return next((g for g in m.groups() if g is not None), "")


def looks_like_card(text: str, lang: Language | None = None) -> bool:
    return bool((lang or default_language()).card_hint_re.search(fold(text)))


def extract_card(text: str, lang: Language | None = None) -> Item:
    lang = lang or default_language()
    norm = fold(text)
    item = Item(kind="card", transcript=text.strip())
    spans: list[tuple[int, int]] = []

    # grade
    m = CARD_GRADE_RE.search(norm)
    if m:
        item.grade = f"{m.group(1).upper()} {m.group(2).replace(',', '.')}"
        spans.append(m.span())
        item.set("grade", item.grade, 0.93, "numeric")
    else:
        m = lang.card_grade_word_re.search(norm)
        if m:
            item.grade = m.group(1).replace(",", ".")
            spans.append(m.span())
            item.set("grade", item.grade, 0.85, "numeric")

    # number
    m = lang.card_number_re.search(mask(norm, spans))
    if m:
        numbers = [g for g in m.groups() if g is not None]
        a, b = lang.to_number(numbers[0]), lang.to_number(numbers[1])
        if a is not None and b is not None:
            item.card_number = f"{int(a)}/{int(b)}"
            item.set("card_number", item.card_number, 0.9, "numeric")
        spans.append(m.span())

    # variant(s): a card can be both "1st Edition" and "Holo"
    variants: list[str] = []
    for pattern, variant in lang.card_variants:
        for mm in re.finditer(pattern, mask(norm, spans)):
            if variant not in variants:
                variants.append(variant)
            spans.append(mm.span())
    if variants:
        item.variant = " ".join(variants)
        item.set("variant", item.variant, 0.9)

    # set
    m = lang.card_set_re.search(mask(norm, spans))
    if m:
        item.set_name = collapse(_first_group(m)).strip()
        item.set("set_name", item.set_name, 0.72)
        spans.append(m.span())

    # condition (raw cards)
    for pattern, cond in lang.card_conditions:
        mm = re.search(pattern, mask(norm, spans))
        if mm:
            item.notes = cond
            item.set("condition", cond, 0.8)
            spans.append(mm.span())
            break

    # language
    for rule, rx in iter_rules(lang):
        if rule.field != "language":
            continue
        mm = rx.search(mask(norm, spans))
        if mm:
            item.language = rule.value
            item.set("language", rule.value, rule.conf)
            spans.append(mm.span())
            break

    # remaining words -> card name
    name = title_span(text, spans, extra_stop=lang.card_stopwords, lang=lang)
    item.raw_title = name
    item.title = title_case(name, lang) if name else ""
    if name:
        item.set("title", item.title, 0.6, "spoken")
    else:
        item.unknown.append("title")

    return item


# ── public entry point ───────────────────────────────────────────────


def split_segments(text: str, lang: Language | None = None) -> list[str]:
    """Split at sentence ends, then at spoken connectives ("poi ho", "il prossimo è").

    Matching runs on the folded text, so accents and capitals do not hide a boundary.
    """
    lang = lang or default_language()
    out: list[str] = []
    for sentence in lang.sentence_re.split(text):
        folded = fold(sentence)
        # cut *before* the connective and keep it: "il prossimo è…" is
        # itself the cue that a new object starts
        cuts = [0] + [m.start() for m in lang.split_re.finditer(folded)] + [len(sentence)]
        pieces = [sentence[a:b] for a, b in zip(cuts, cuts[1:])]
        out += [p.strip(" ,.;") for p in pieces]
    return [p for p in out if p]


def guess_kind(text: str, fallback: str = "game", lang: Language | None = None) -> str:
    if looks_like_card(text, lang):
        return "card"
    if mentions_console(text, lang):
        return "game"
    return fallback


def extract_one(text: str, kind: str, lang: Language | None = None) -> Item:
    return extract_card(text, lang) if kind == "card" else extract_game(text, lang)


def extract(text: str, kind: str | None = None, lang: Language | None = None) -> list[Item]:
    """Parse one utterance into zero or more draft items (stateless)."""
    lang = lang or default_language()
    text = (text or "").strip()
    if not text:
        return []
    items = [extract_one(seg, kind or guess_kind(seg, lang=lang), lang) for seg in split_segments(text, lang)]
    return items or [extract_one(text, kind or guess_kind(text, lang=lang), lang)]
