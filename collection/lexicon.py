"""Language-neutral lexicons: consoles, editions and region codes.

The spoken-language rules live in the language packs (``collection.languages``).
Each rule maps a phrase to a *typed decision* on one field. Rules are consumed
in priority order and their spans are masked out of the text, so a negative
rule ("without the box") always wins over the positive one ("box") and the
matched words never leak into the extracted title.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache
from typing import Any

from .languages import ITALIAN, Language, Rule, default_language


# ── Consoles ─────────────────────────────────────────────────────────
#
# Platform codes (DS, NSW, WII, ...) are stored, so they must stay stable.
# Avoid bare words that are also common in titles ("advance", "vita", "genesis"): they would be masked out of "Advance Wars".


@dataclass(frozen=True)
class Platform:
    code: str
    label: str
    group: str
    patterns: tuple[str, ...]
    conf: float = 0.95


PLATFORMS: tuple[Platform, ...] = (
    # ---- Nintendo home ---------------------------------------------------
    Platform("NES", "Nintendo NES / Famicom", "Nintendo",
             (r"\bnintendo\s+entertainment\s+system\b", r"\bnes\b", r"\bfamicom\b", r"\bnintendo\s+8\s*bit\b")),
    Platform("FDS", "Famicom Disk System", "Nintendo",
             (r"\bfamicom\s+disk\s+system\b",), 0.97),
    Platform("SNES", "Super Nintendo / SNES", "Nintendo",
             (r"\bsuper\s+nintendo\b", r"\bsnes\b", r"\bsuper\s+famicom\b"), 0.96),
    Platform("N64", "Nintendo 64", "Nintendo",
             (r"\bnintendo\s*64\b", r"\bn\s*64\b"), 0.97),
    Platform("64DD", "Nintendo 64DD", "Nintendo", (r"\b64\s*dd\b",), 0.97),
    Platform("GC", "Nintendo GameCube", "Nintendo",
             (r"\bgame\s*cube\b", r"\bgamecube\b", r"\bnintendo\s+gamecube\b"), 0.96),
    Platform("WII", "Nintendo Wii", "Nintendo", (r"\bnintendo\s+wii\b", r"\bwii\b"), 0.94),
    Platform("WIIU", "Nintendo Wii U", "Nintendo", (r"\bwii\s*u\b", r"\bwiiu\b"), 0.97),
    Platform("NSW", "Nintendo Switch", "Nintendo",
             (r"\bnintendo\s+switch\b", r"\bswitch\b", r"\bswicth\b", r"\bswich\b",
              r"\bswitch\s+oled\b", r"\bswitch\s+lite\b"), 0.93),
    Platform("NSW2", "Nintendo Switch 2", "Nintendo",
             (r"\bswitch\s*2\b", r"\bnintendo\s+switch\s*2\b"), 0.97),
    # ---- Nintendo portable ----------------------------------------------
    Platform("GW", "Game & Watch", "Nintendo portatili",
             (r"\bgame\s*(?:&|and)\s*watch\b",), 0.97),
    Platform("GB", "Game Boy", "Nintendo portatili",
             (r"\bgame\s*boy\b", r"\bgb\b", r"\bgameboy\b"), 0.90),
    Platform("GBC", "Game Boy Color", "Nintendo portatili",
             (r"\bgame\s*boy\s+colou?r\b", r"\bgbc\b", r"\bgameboy\s+colou?r\b"), 0.96),
    Platform("GBA", "Game Boy Advance", "Nintendo portatili",
             (r"\bgame\s*boy\s+advance\b", r"\bgameboy\s+advance\b", r"\bgba\b",
              r"\bgame\s*boy\s+micro\b"), 0.96),
    Platform("VB", "Virtual Boy", "Nintendo portatili", (r"\bvirtual\s+boy\b",), 0.97),
    Platform("PMINI", "Pokémon Mini", "Nintendo portatili", (r"\bpokemon\s+mini\b",), 0.97),
    Platform("DS", "Nintendo DS", "Nintendo portatili",
             (r"\bnintendo\s+ds\b", r"\bnds\b", r"\bds\b"), 0.88),
    Platform("DSL", "Nintendo DS Lite", "Nintendo portatili", (r"\bds\s*lite\b",), 0.96),
    Platform("DSI", "Nintendo DSi", "Nintendo portatili",
             (r"\bnintendo\s+dsi\b", r"\bdsi\b"), 0.96),
    Platform("3DS", "Nintendo 3DS", "Nintendo portatili",
             (r"\bnintendo\s+3\s*ds\b", r"\b3\s*ds\b"), 0.95),
    Platform("2DS", "Nintendo 2DS", "Nintendo portatili",
             (r"\bnintendo\s+2\s*ds\b", r"\b2\s*ds\b"), 0.96),
    Platform("N3DS", "New Nintendo 3DS", "Nintendo portatili",
             (r"\bnew\s+nintendo\s+3\s*ds\b", r"\bnew\s+3\s*ds\b", r"\bn3ds\b"), 0.96),
    # ---- PlayStation ----------------------------------------------------
    Platform("PS1", "PlayStation 1", "PlayStation",
             (r"\bplay\s*station\s*(?:1|one)\b", r"\bps\s*1\b", r"\bpsx\b", r"\bps\s+one\b"), 0.95),
    Platform("PS2", "PlayStation 2", "PlayStation",
             (r"\bplay\s*station\s*2\b", r"\bps\s*2\b", r"\bplay\s*2\b"), 0.97),
    Platform("PS3", "PlayStation 3", "PlayStation",
             (r"\bplay\s*station\s*3\b", r"\bps\s*3\b", r"\bplay\s*3\b"), 0.97),
    Platform("PS4", "PlayStation 4", "PlayStation",
             (r"\bplay\s*station\s*4\b", r"\bps\s*4\b", r"\bplay\s*4\b"), 0.97),
    Platform("PS5", "PlayStation 5", "PlayStation",
             (r"\bplay\s*station\s*5\b", r"\bps\s*5\b", r"\bplay\s*5\b"), 0.97),
    Platform("PSP", "PlayStation Portable", "PlayStation",
             (r"\bplay\s*station\s+portable\b", r"\bpsp\b"), 0.97),
    Platform("PSV", "PlayStation Vita", "PlayStation",
             (r"\bplay\s*station\s+vita\b", r"\bps\s*vita\b", r"\bpsvita\b"), 0.96),
    Platform("PSVR", "PlayStation VR", "PlayStation",
             (r"\bplay\s*station\s+vr\b", r"\bps\s*vr\b"), 0.95),
    # ---- Xbox -----------------------------------------------------------
    Platform("XBOX", "Xbox (originale)", "Xbox", (r"\bxbox\b", r"\bx\s*box\b"), 0.90),
    Platform("X360", "Xbox 360", "Xbox",
             (r"\bx\s*box\s*360\b", r"\bx\s*360\b"), 0.97),
    Platform("XONE", "Xbox One", "Xbox", (r"\bx\s*box\s+one\b", r"\bx\s*one\b"), 0.97),
    Platform("XSX", "Xbox Series X/S", "Xbox",
             (r"\bx\s*box\s+series\s*[xs]?\b",), 0.97),
    # ---- Sega -----------------------------------------------------------
    Platform("SG1000", "Sega SG-1000", "Sega", (r"\bsg\s*-?\s*1000\b",), 0.97),
    Platform("SMS", "Sega Master System", "Sega", (r"\bmaster\s+system\b",), 0.96),
    Platform("MD", "Sega Mega Drive / Genesis", "Sega",
             (r"\bmega\s*drive\b", r"\bsega\s+genesis\b"), 0.96),
    Platform("MCD", "Sega Mega-CD / Sega CD", "Sega",
             (r"\bmega\s*-?\s*cd\b", r"\bsega\s+cd\b"), 0.97),
    Platform("32X", "Sega 32X", "Sega", (r"\b32\s*x\b",), 0.96),
    Platform("SAT", "Sega Saturn", "Sega", (r"\bsega\s+saturn\b", r"\bsaturn\b"), 0.95),
    Platform("DC", "Sega Dreamcast", "Sega", (r"\bdreamcast\b",), 0.97),
    Platform("GG", "Sega Game Gear", "Sega", (r"\bgame\s*gear\b",), 0.97),
    Platform("NOMAD", "Sega Nomad", "Sega", (r"\bsega\s+nomad\b",), 0.97),
    Platform("PICO", "Sega Pico", "Sega", (r"\bsega\s+pico\b",), 0.97),
    # ---- Atari ----------------------------------------------------------
    Platform("A2600", "Atari 2600", "Atari",
             (r"\batari\s*2600\b", r"\batari\s+vcs\b", r"\b2600\b"), 0.96),
    Platform("A5200", "Atari 5200", "Atari", (r"\batari\s*5200\b",), 0.97),
    Platform("A7800", "Atari 7800", "Atari", (r"\batari\s*7800\b",), 0.97),
    Platform("LYNX", "Atari Lynx", "Atari", (r"\batari\s+lynx\b",), 0.97),
    Platform("JAG", "Atari Jaguar", "Atari", (r"\batari\s+jaguar\b",), 0.97),
    Platform("JAGCD", "Atari Jaguar CD", "Atari", (r"\b(?:atari\s+)?jaguar\s+cd\b",), 0.98),
    Platform("AST", "Atari ST", "Atari", (r"\batari\s+st\b",), 0.96),
    # ---- NEC / SNK / altri giapponesi -----------------------------------
    Platform("PCE", "PC Engine / TurboGrafx-16", "NEC · SNK · Bandai",
             (r"\bpc\s*engine\b", r"\bturbo\s*grafx\b"), 0.96),
    Platform("PCECD", "PC Engine CD / TurboGrafx-CD", "NEC · SNK · Bandai",
             (r"\bpc\s*engine\s+cd\b", r"\bturbo\s*grafx\s+cd\b", r"\bturbo\s*cd\b"), 0.97),
    Platform("PCFX", "NEC PC-FX", "NEC · SNK · Bandai", (r"\bpc\s*-?\s*fx\b",), 0.96),
    Platform("NEOGEO", "Neo Geo AES/MVS", "NEC · SNK · Bandai",
             (r"\bneo\s*geo(?:\s+(?:aes|mvs))?\b",), 0.95),
    Platform("NEOCD", "Neo Geo CD", "NEC · SNK · Bandai", (r"\bneo\s*geo\s+cd\b",), 0.97),
    Platform("NGP", "Neo Geo Pocket / Color", "NEC · SNK · Bandai",
             (r"\bneo\s*geo\s+pocket(?:\s+colou?r)?\b",), 0.97),
    Platform("WS", "WonderSwan / Color", "NEC · SNK · Bandai",
             (r"\bwonder\s*swan(?:\s+colou?r|\s+crystal)?\b",), 0.97),
    # ---- altre console --------------------------------------------------
    Platform("3DO", "3DO", "Altre console", (r"\b3\s*do\b",), 0.95),
    Platform("CDI", "Philips CD-i", "Altre console", (r"\bcd\s*-\s*i\b", r"\bcdi\b", r"\bphilips\s+cd\s*-?\s*i\b"), 0.95),
    Platform("INTV", "Intellivision", "Altre console", (r"\bintellivision\b",), 0.97),
    Platform("COLECO", "ColecoVision", "Altre console", (r"\bcoleco\s*vision\b",), 0.97),
    Platform("VECTREX", "Vectrex", "Altre console", (r"\bvectrex\b",), 0.97),
    Platform("ODY2", "Philips Videopac / Odyssey²", "Altre console",
             (r"\bvideopac\b", r"\bodyssey\s*2\b"), 0.96),
    Platform("NGAGE", "Nokia N-Gage", "Altre console", (r"\bn\s*-?\s*gage\b",), 0.97),
    Platform("GIZMO", "Gizmondo", "Altre console", (r"\bgizmondo\b",), 0.97),
    Platform("OUYA", "Ouya", "Altre console", (r"\bouya\b",), 0.97),
    Platform("EVERCADE", "Evercade", "Altre console", (r"\bevercade\b",), 0.97),
    Platform("PLAYDATE", "Playdate", "Altre console", (r"\bplaydate\b",), 0.95),
    Platform("APOCKET", "Analogue Pocket", "Altre console", (r"\banalogue\s+pocket\b",), 0.97),
    Platform("VR", "Visori VR (Quest ecc.)", "Altre console",
             (r"\b(?:meta|oculus)\s+quest\b",), 0.95),
    # ---- computer -------------------------------------------------------
    Platform("PC", "PC", "Computer",
             (r"\bpc\s+windows\b", r"\bpc\s+cd\s*-?\s*rom\b", r"\bpc\b"), 0.92),
    Platform("MAC", "Mac", "Computer", (r"\bmacintosh\b",), 0.93),
    Platform("C64", "Commodore 64", "Computer",
             (r"\bcommodore\s*64\b", r"\bc\s*64\b"), 0.97),
    Platform("AMIGA", "Commodore Amiga", "Computer", (r"\bamiga\b",), 0.95),
    Platform("CD32", "Amiga CD32", "Computer", (r"\bcd\s*32\b",), 0.97),
    Platform("MSX", "MSX", "Computer", (r"\bmsx\s*2?\b",), 0.97),
    Platform("ZX", "ZX Spectrum", "Computer", (r"\bzx\s+spectrum\b", r"\bspectrum\b"), 0.95),
    Platform("CPC", "Amstrad CPC", "Computer", (r"\bamstrad(?:\s+cpc)?\b",), 0.96),
    Platform("SDECK", "Steam Deck", "Computer", (r"\bsteam\s*deck\b",), 0.97),
    # ---- mobile ---------------------------------------------------------
    Platform("MOBILE", "Mobile / iOS / Android", "Altre console",
             (r"\biphone\b", r"\bandroid\b", r"\bios\b"), 0.90),
)

PLATFORM_BY_CODE: dict[str, Platform] = {p.code: p for p in PLATFORMS}
CONSOLE_LABELS: dict[str, str] = {p.code: p.label for p in PLATFORMS}


def console_groups() -> list[dict[str, Any]]:
    """Platforms grouped for the UI (<optgroup>), in declaration order."""
    groups: dict[str, list[dict[str, str]]] = {}
    for p in PLATFORMS:
        groups.setdefault(p.group, []).append({"code": p.code, "label": p.label})
    return [{"group": g, "items": items} for g, items in groups.items()]


#: Region/language codes with the labels the UI shows (Italian).
LANGUAGES: dict[str, str] = dict(ITALIAN.region_labels)

EDITIONS: tuple[str, ...] = (
    "Steelbook Edition",
    "Collector's Edition",
    "Limited Edition",
    "Playstation Hits",
    "Platinum",
    "Players Choice / Nintendo Selects",
    "Classics",
    "Day One Edition",
    "Game of the Year",
    "Deluxe Edition",
    "Special Edition",
    "Complete Edition",
)

# ── Rules ────────────────────────────────────────────────────────────


def iter_rules(lang: Language | None = None) -> list[tuple[Rule, re.Pattern[str]]]:
    """The pack's rules plus one console rule per platform, sorted by priority."""
    return _compiled_rules(lang or default_language())


@cache
def _compiled_rules(lang: Language) -> list[tuple[Rule, re.Pattern[str]]]:
    console_rules = (
        Rule("console", p.code, (*p.patterns, *lang.platform_patterns.get(p.code, ())), p.conf, order=4)
        for p in PLATFORMS
    )
    return sorted(
        ((r, re.compile(p)) for r in (*lang.rules, *console_rules) for p in r.patterns),
        key=lambda rp: (rp[0].order, -rp[0].conf, -len(rp[1].pattern)),
    )
