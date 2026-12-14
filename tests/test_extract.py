"""Parser regression tests. Run with: .venv/bin/pytest -q"""

from __future__ import annotations

import pytest

from collection.decider import NullBackend, build_questions, refine
from collection.extract import extract, looks_like_card


def one(text: str):
    items = extract(text)
    assert items, f"nothing parsed from {text!r}"
    return items[0]


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Ho una copia di Dark Souls 1 per Xbox 360 con scatola ma mancano le istruzioni",
         dict(console="X360", has_box=True, has_manual=False)),
        ("Pokémon Smeraldo è completo, direi condizioni 8 su 10",
         dict(console="GBA", has_box=True, has_manual=True, condition_score=8)),
        ("Metroid Prime Trilogy per Wii in italiano, con manuale e libretti",
         dict(console="WII", language="ITA", has_manual=True, has_extras=True)),
        ("The Last of Us Remastered per PS4 versione Playstation Hits senza istruzioni",
         dict(console="PS4", edition="Playstation Hits", has_manual=False)),
        ("Persona 5 Royale steelbook per PS5 sigillato",
         dict(console="PS5", edition="Steelbook Edition", sealed=True)),
        ("Super Mario Galaxy + Galaxy 2 per Switch in italiano completo",
         dict(console="NSW", language="ITA", has_box=True, has_manual=True)),
        ("Final Fantasy I-VI Collection per Switch americano, mancano i libretti",
         dict(console="NSW", language="US", has_extras=False)),
        ("Bloodborne GOTY per Playstation 4 con scatola rovinata",
         dict(console="PS4", edition="Game of the Year", notes="Box slightly ruined")),
        ("Final Fantasy sette per Playstation 1 in giapponese",
         dict(console="PS1", language="JAP")),
        ("Nintendo World Championship per Switch giapponese special edition",
         dict(console="NSW", language="JAP", edition="Special Edition")),
    ],
)
def test_games(text, expected):
    item = one(text)
    assert item.kind == "game"
    for key, value in expected.items():
        assert getattr(item, key) == value, (key, getattr(item, key), value)


def test_title_is_kept_as_spoken_and_canonical_is_resolved():
    item = one("Pokémon Smeraldo per Game Boy Advance, completo")
    assert item.title == "Smeraldo"
    assert item.brand == "Pokémon"
    assert item.canonical_title == "Pokemon Emerald Version"


def test_unknown_game_keeps_raw_title():
    item = one("Ho una copia di Dark Souls 1 per Xbox 360")
    assert item.title == "Dark Souls 1"
    assert item.canonical_title == ""


def test_negation_beats_positive():
    item = one("Non è sigillato, ha la scatola ma senza manuale")
    assert item.sealed is False
    assert item.has_box is True
    assert item.has_manual is False


def test_multi_item_split():
    items = extract(
        "Ho Dark Souls per Xbox 360 con scatola e poi Metroid Dread per Switch completo"
    )
    assert len(items) == 2
    assert items[0].console == "X360"
    assert items[1].console == "NSW"


@pytest.mark.parametrize(
    "text,title,console",
    [
        ("Pokémon Esploratori del Cielo per DS", "Esploratori del Cielo", "DS"),
        ("Advance Wars per Game Boy Advance senza scatola", "Advance Wars", "GBA"),
        ("Final Fantasy sette per Playstation 1", "Final Fantasy 7", "PS1"),
        ("Sonic per Mega Drive", "Sonic", "MD"),
        ("Gran Turismo per PS Vita", "Gran Turismo", "PSV"),
        ("Bomberman per PC Engine", "Bomberman", "PCE"),
        ("Metal Slug per Neo Geo Pocket Color", "Metal Slug", "NGP"),
        ("Pitfall per Atari 2600", "Pitfall", "A2600"),
    ],
)
def test_titles_keep_inner_words_and_consoles(text, title, console):
    item = one(text)
    assert f"{item.brand} {item.title}".strip().endswith(title)
    assert item.console == console


@pytest.mark.parametrize("text", [
    "e ci sono anche i libretti", "non ha più la scatola", "direi un 7",
    "la scatola è un po' rovinata", "allora vediamo", "è un po' graffiato",
])
def test_detail_only_sentences_have_no_title(text):
    assert not one(text).has_title


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Carta Pokémon Charizard prima edizione ologramma, numero 4 su 102, PSA 9",
         dict(title="Charizard", card_number="4/102", grade="PSA 9", variant="1st Edition Holo")),
        ("carta Pikachu reverse holo set Base Set in italiano gradazione 8",
         dict(title="Pikachu", variant="Reverse Holo", language="ITA", set_name="base set")),
    ],
)
def test_cards(text, expected):
    assert looks_like_card(text)
    item = one(text)
    assert item.kind == "card"
    for key, value in expected.items():
        assert getattr(item, key) == value, (key, getattr(item, key), value)


def test_questions_only_cover_ambiguous_fields():
    item = one("Dark Souls per Xbox 360 con scatola, mancano le istruzioni")
    questions = build_questions(item)
    assert "console" not in questions       # already known with high confidence
    assert "box" not in questions
    assert "manual" not in questions
    assert "language" not in questions      # never hinted at: do not let the model guess


def test_refine_applies_probable_answers():
    item = one("Dark Souls per Xbox 360")

    class Fake:
        name = "fake"

        def decide(self, state, questions):
            return {
                "language": {"choice": "ITA", "prob": 0.91},
                "manual": {"noul": False, "prob": 0.88},
            }

    refine(item, Fake())
    assert item.language == "ITA"
    assert item.has_manual is False


def test_refine_ignores_low_confidence():
    item = one("Dark Souls per Xbox 360")

    class Fake:
        name = "fake"

        def decide(self, state, questions):
            return {"console": {"choice": "PS5", "prob": 0.21}}

    refine(item, Fake())
    assert item.console == "X360"


def test_null_backend_is_a_noop():
    item = one("Dark Souls per Xbox 360")
    before = item.console
    refine(item, NullBackend())
    assert item.console == before


def test_catalogue_does_not_guess_sequels_or_other_consoles():
    from collection.titles import resolve
    # a bare franchise name is not whichever sequel the catalogue holds
    [item] = extract("Metroid per GameCube")
    assert item.canonical_title == "" and item.console == "GC"
    # an unknown Pokémon title is not another Pokémon game
    assert not [c for c in resolve("pokemon mondo misterioso") if c.score >= 0.78]
    [item] = extract("Pokémon Rosso")
    assert item.canonical_title == "Pokemon Red" and item.console == "GB"
