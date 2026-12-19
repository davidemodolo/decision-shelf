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
    #: Wikidata item of the platform, for the catalogue; None for platforms it leaves out.
    qid: str | None = None


PLATFORMS: tuple[Platform, ...] = (
    Platform("NES", "Nintendo NES / Famicom", "Nintendo", "Q172742"),
    Platform("FDS", "Famicom Disk System", "Nintendo", "Q135321"),
    Platform("SNES", "Super Nintendo / SNES", "Nintendo", "Q183259"),
    Platform("N64", "Nintendo 64", "Nintendo", "Q184839"),
    Platform("64DD", "Nintendo 64DD", "Nintendo", "Q253044"),
    Platform("GC", "Nintendo GameCube", "Nintendo", "Q182172"),
    Platform("WII", "Nintendo Wii", "Nintendo", "Q8079"),
    Platform("WIIU", "Nintendo Wii U", "Nintendo", "Q56942"),
    Platform("NSW", "Nintendo Switch", "Nintendo", "Q19610114"),
    Platform("NSW2", "Nintendo Switch 2", "Nintendo", "Q122761124"),
    Platform("GW", "Game & Watch", "Nintendo handhelds", "Q215034"),
    Platform("GB", "Game Boy", "Nintendo handhelds", "Q186437"),
    Platform("GBC", "Game Boy Color", "Nintendo handhelds", "Q203992"),
    Platform("GBA", "Game Boy Advance", "Nintendo handhelds", "Q188642"),
    Platform("VB", "Virtual Boy", "Nintendo handhelds", "Q164651"),
    Platform("PMINI", "Pokémon Mini", "Nintendo handhelds", "Q1759168"),
    Platform("DS", "Nintendo DS", "Nintendo handhelds", "Q170323"),
    Platform("DSL", "Nintendo DS Lite", "Nintendo handhelds"),
    Platform("DSI", "Nintendo DSi", "Nintendo handhelds", "Q637178"),
    Platform("3DS", "Nintendo 3DS", "Nintendo handhelds", "Q203597"),
    Platform("2DS", "Nintendo 2DS", "Nintendo handhelds"),
    Platform("N3DS", "New Nintendo 3DS", "Nintendo handhelds", "Q17679679"),
    Platform("PS1", "PlayStation 1", "PlayStation", "Q10677"),
    Platform("PS2", "PlayStation 2", "PlayStation", "Q10680"),
    Platform("PS3", "PlayStation 3", "PlayStation", "Q10683"),
    Platform("PS4", "PlayStation 4", "PlayStation", "Q5014725"),
    Platform("PS5", "PlayStation 5", "PlayStation", "Q63184502"),
    Platform("PSP", "PlayStation Portable", "PlayStation", "Q170325"),
    Platform("PSV", "PlayStation Vita", "PlayStation", "Q188808"),
    Platform("PSVR", "PlayStation VR", "PlayStation", "Q16011703"),
    Platform("XBOX", "Xbox (original)", "Xbox", "Q132020"),
    Platform("X360", "Xbox 360", "Xbox", "Q48263"),
    Platform("XONE", "Xbox One", "Xbox", "Q13361286"),
    Platform("XSX", "Xbox Series X/S", "Xbox", "Q98973368"),
    Platform("SG1000", "Sega SG-1000", "Sega", "Q1136956"),
    Platform("SMS", "Sega Master System", "Sega", "Q209868"),
    Platform("MD", "Sega Mega Drive / Genesis", "Sega", "Q10676"),
    Platform("MCD", "Sega Mega-CD / Sega CD", "Sega", "Q1047516"),
    Platform("32X", "Sega 32X", "Sega", "Q1063978"),
    Platform("SAT", "Sega Saturn", "Sega", "Q200912"),
    Platform("DC", "Sega Dreamcast", "Sega", "Q184198"),
    Platform("GG", "Sega Game Gear", "Sega", "Q751719"),
    Platform("NOMAD", "Sega Nomad", "Sega"),
    Platform("PICO", "Sega Pico", "Sega", "Q1374482"),
    Platform("A2600", "Atari 2600", "Atari", "Q206261"),
    Platform("A5200", "Atari 5200", "Atari", "Q743222"),
    Platform("A7800", "Atari 7800", "Atari", "Q753600"),
    Platform("LYNX", "Atari Lynx", "Atari", "Q753657"),
    Platform("JAG", "Atari Jaguar", "Atari", "Q650601"),
    Platform("JAGCD", "Atari Jaguar CD", "Atari", "Q2739670"),
    Platform("AST", "Atari ST", "Atari", "Q627302"),
    Platform("PCE", "PC Engine / TurboGrafx-16", "NEC · SNK · Bandai", "Q1057377"),
    Platform("PCECD", "PC Engine CD / TurboGrafx-CD", "NEC · SNK · Bandai", "Q10854461"),
    Platform("PCFX", "NEC PC-FX", "NEC · SNK · Bandai", "Q1136902"),
    Platform("NEOGEO", "Neo Geo AES/MVS", "NEC · SNK · Bandai", "Q1054350"),
    Platform("NEOCD", "Neo Geo CD", "NEC · SNK · Bandai", "Q2703883"),
    Platform("NGP", "Neo Geo Pocket / Color", "NEC · SNK · Bandai", "Q1977455"),
    Platform("WS", "WonderSwan / Color", "NEC · SNK · Bandai", "Q1065792"),
    Platform("3DO", "3DO", "Other consoles"),
    Platform("CDI", "Philips CD-i", "Other consoles", "Q1023103"),
    Platform("INTV", "Intellivision", "Other consoles", "Q1061441"),
    Platform("COLECO", "ColecoVision", "Other consoles", "Q1046862"),
    Platform("VECTREX", "Vectrex", "Other consoles", "Q767631"),
    Platform("ODY2", "Philips Videopac / Odyssey²", "Other consoles", "Q576932"),
    Platform("NGAGE", "Nokia N-Gage", "Other consoles", "Q336434"),
    Platform("GIZMO", "Gizmondo", "Other consoles", "Q909005"),
    Platform("OUYA", "Ouya", "Other consoles", "Q1391641"),
    Platform("EVERCADE", "Evercade", "Other consoles", "Q74408971"),
    Platform("PLAYDATE", "Playdate", "Other consoles", "Q63993524"),
    Platform("APOCKET", "Analogue Pocket", "Other consoles"),
    Platform("VR", "VR headsets (Quest etc.)", "Other consoles"),
    Platform("MOBILE", "Mobile / iOS / Android", "Other consoles"),
    Platform("PC", "PC", "Computers"),
    Platform("MAC", "Mac", "Computers"),
    Platform("C64", "Commodore 64", "Computers", "Q99775"),
    Platform("AMIGA", "Commodore Amiga", "Computers", "Q100047"),
    Platform("CD32", "Amiga CD32", "Computers", "Q695161"),
    Platform("MSX", "MSX", "Computers", "Q853547"),
    Platform("ZX", "ZX Spectrum", "Computers", "Q23882"),
    Platform("CPC", "Amstrad CPC", "Computers", "Q478829"),
    Platform("SDECK", "Steam Deck", "Computers", "Q107542665"),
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
