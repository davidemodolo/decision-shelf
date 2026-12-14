"""Italian pack: spoken console names that moved out of the shared lexicon keep working."""

from __future__ import annotations

import pytest

from collection.extract import extract
from collection.languages import get_language

IT = get_language("it")


@pytest.mark.parametrize("spoken,code", [
    ("Playstation uno", "PS1"), ("la prima Playstation", "PS1"), ("Playstation due", "PS2"),
    ("Playstation tre", "PS3"), ("Playstation quattro", "PS4"), ("Playstation cinque", "PS5"),
    ("Playstation 2", "PS2"), ("Playstation one", "PS1"),
    ("Nintendo sessantaquattro", "N64"), ("Switch due", "NSW2"), ("tre DS", "3DS"),
    ("Game e Watch", "GW"), ("Game and Watch", "GW"), ("Xbox trecentosessanta", "X360"),
    ("Odyssey due", "ODY2"), ("tre D O", "3DO"), ("cellulare", "MOBILE"),
    ("per PC", "PC"), ("su Mac", "MAC"), ("versione PC", "PC"),
])
def test_italian_console_names(spoken, code):
    [item] = extract(f"Zelda per {spoken}" if not spoken.startswith(("per ", "su ", "versione ")) else f"Zelda {spoken}",
                     lang=IT)
    assert item.console == code
    assert item.title == "Zelda"


@pytest.mark.parametrize("verb", ["trovato", "ritrovato", "comprato", "acquistato", "preso", "recuperato", "ricevuto"])
def test_acquisition_verbs_before_the_title_are_not_part_of_it(verb):
    assert extract(f"Ho {verb} Dark Souls per Xbox 360", lang=IT)[0].title == "Dark Souls"


def test_acquisition_verb_inside_a_longer_title_is_kept():
    assert extract("Ho trovato Il Trovato Magico per Xbox 360", lang=IT)[0].title == "Il Trovato Magico"
