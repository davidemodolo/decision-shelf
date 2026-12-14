"""Closed vocabularies the decision model chooses from: platforms, regions and editions.

Platform and region codes are stored in the database, so they must stay stable.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Platform:
    code: str
    label: str
    group: str


PLATFORMS: tuple[Platform, ...] = (
    Platform("NES", "Nintendo NES / Famicom", "Nintendo"),
    Platform("FDS", "Famicom Disk System", "Nintendo"),
    Platform("SNES", "Super Nintendo / SNES", "Nintendo"),
    Platform("N64", "Nintendo 64", "Nintendo"),
    Platform("64DD", "Nintendo 64DD", "Nintendo"),
    Platform("GC", "Nintendo GameCube", "Nintendo"),
    Platform("WII", "Nintendo Wii", "Nintendo"),
    Platform("WIIU", "Nintendo Wii U", "Nintendo"),
    Platform("NSW", "Nintendo Switch", "Nintendo"),
    Platform("NSW2", "Nintendo Switch 2", "Nintendo"),
    Platform("GW", "Game & Watch", "Nintendo handhelds"),
    Platform("GB", "Game Boy", "Nintendo handhelds"),
    Platform("GBC", "Game Boy Color", "Nintendo handhelds"),
    Platform("GBA", "Game Boy Advance", "Nintendo handhelds"),
    Platform("VB", "Virtual Boy", "Nintendo handhelds"),
    Platform("PMINI", "Pokémon Mini", "Nintendo handhelds"),
    Platform("DS", "Nintendo DS", "Nintendo handhelds"),
    Platform("DSL", "Nintendo DS Lite", "Nintendo handhelds"),
    Platform("DSI", "Nintendo DSi", "Nintendo handhelds"),
    Platform("3DS", "Nintendo 3DS", "Nintendo handhelds"),
    Platform("2DS", "Nintendo 2DS", "Nintendo handhelds"),
    Platform("N3DS", "New Nintendo 3DS", "Nintendo handhelds"),
    Platform("PS1", "PlayStation 1", "PlayStation"),
    Platform("PS2", "PlayStation 2", "PlayStation"),
    Platform("PS3", "PlayStation 3", "PlayStation"),
    Platform("PS4", "PlayStation 4", "PlayStation"),
    Platform("PS5", "PlayStation 5", "PlayStation"),
    Platform("PSP", "PlayStation Portable", "PlayStation"),
    Platform("PSV", "PlayStation Vita", "PlayStation"),
    Platform("PSVR", "PlayStation VR", "PlayStation"),
    Platform("XBOX", "Xbox (original)", "Xbox"),
    Platform("X360", "Xbox 360", "Xbox"),
    Platform("XONE", "Xbox One", "Xbox"),
    Platform("XSX", "Xbox Series X/S", "Xbox"),
    Platform("SG1000", "Sega SG-1000", "Sega"),
    Platform("SMS", "Sega Master System", "Sega"),
    Platform("MD", "Sega Mega Drive / Genesis", "Sega"),
    Platform("MCD", "Sega Mega-CD / Sega CD", "Sega"),
    Platform("32X", "Sega 32X", "Sega"),
    Platform("SAT", "Sega Saturn", "Sega"),
    Platform("DC", "Sega Dreamcast", "Sega"),
    Platform("GG", "Sega Game Gear", "Sega"),
    Platform("NOMAD", "Sega Nomad", "Sega"),
    Platform("PICO", "Sega Pico", "Sega"),
    Platform("A2600", "Atari 2600", "Atari"),
    Platform("A5200", "Atari 5200", "Atari"),
    Platform("A7800", "Atari 7800", "Atari"),
    Platform("LYNX", "Atari Lynx", "Atari"),
    Platform("JAG", "Atari Jaguar", "Atari"),
    Platform("JAGCD", "Atari Jaguar CD", "Atari"),
    Platform("AST", "Atari ST", "Atari"),
    Platform("PCE", "PC Engine / TurboGrafx-16", "NEC · SNK · Bandai"),
    Platform("PCECD", "PC Engine CD / TurboGrafx-CD", "NEC · SNK · Bandai"),
    Platform("PCFX", "NEC PC-FX", "NEC · SNK · Bandai"),
    Platform("NEOGEO", "Neo Geo AES/MVS", "NEC · SNK · Bandai"),
    Platform("NEOCD", "Neo Geo CD", "NEC · SNK · Bandai"),
    Platform("NGP", "Neo Geo Pocket / Color", "NEC · SNK · Bandai"),
    Platform("WS", "WonderSwan / Color", "NEC · SNK · Bandai"),
    Platform("3DO", "3DO", "Other consoles"),
    Platform("CDI", "Philips CD-i", "Other consoles"),
    Platform("INTV", "Intellivision", "Other consoles"),
    Platform("COLECO", "ColecoVision", "Other consoles"),
    Platform("VECTREX", "Vectrex", "Other consoles"),
    Platform("ODY2", "Philips Videopac / Odyssey²", "Other consoles"),
    Platform("NGAGE", "Nokia N-Gage", "Other consoles"),
    Platform("GIZMO", "Gizmondo", "Other consoles"),
    Platform("OUYA", "Ouya", "Other consoles"),
    Platform("EVERCADE", "Evercade", "Other consoles"),
    Platform("PLAYDATE", "Playdate", "Other consoles"),
    Platform("APOCKET", "Analogue Pocket", "Other consoles"),
    Platform("VR", "VR headsets (Quest etc.)", "Other consoles"),
    Platform("MOBILE", "Mobile / iOS / Android", "Other consoles"),
    Platform("PC", "PC", "Computers"),
    Platform("MAC", "Mac", "Computers"),
    Platform("C64", "Commodore 64", "Computers"),
    Platform("AMIGA", "Commodore Amiga", "Computers"),
    Platform("CD32", "Amiga CD32", "Computers"),
    Platform("MSX", "MSX", "Computers"),
    Platform("ZX", "ZX Spectrum", "Computers"),
    Platform("CPC", "Amstrad CPC", "Computers"),
    Platform("SDECK", "Steam Deck", "Computers"),
)

CONSOLE_LABELS: dict[str, str] = {p.code: p.label for p in PLATFORMS}

#: Game language or region of the copy.
REGIONS: dict[str, str] = {
    "ITA": "Italian",
    "PAL": "PAL (generic Europe)",
    "UK": "English / UK",
    "ESP": "Spanish",
    "FRA": "French",
    "GER": "German",
    "JAP": "Japanese",
    "US": "American / NTSC",
    "KOR": "Korean",
    "CHN": "Chinese / Asia",
}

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


def console_groups() -> list[dict[str, Any]]:
    """Platforms grouped for the UI (<optgroup>), in declaration order."""
    groups: dict[str, list[dict[str, str]]] = {}
    for p in PLATFORMS:
        groups.setdefault(p.group, []).append({"code": p.code, "label": p.label})
    return [{"group": g, "items": items} for g, items in groups.items()]
