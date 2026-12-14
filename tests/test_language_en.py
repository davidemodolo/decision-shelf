"""English language pack: extraction, conversation flow and decision-model texts."""

from __future__ import annotations

import pytest

from collection.conversation import Conversation, MemoryStore, match_command, summary
from collection.decider import build_questions, ask_new_item, refine
from collection.extract import extract, looks_like_card, split_segments
from collection.languages import get_language

EN = get_language("en")


def one(text: str):
    items = extract(text, lang=EN)
    assert items, f"nothing parsed from {text!r}"
    return items[0]


def run(*utterances, backend=None):
    store = MemoryStore()
    conv = Conversation(store=store, backend=backend, language="en")
    for utterance in utterances:
        conv.hear(utterance)
    return conv, store


def saved(store):
    return list(store.items.values())


@pytest.mark.parametrize(
    "text,expected",
    [
        ("I have Dark Souls for Xbox 360 with the box but the manual is missing",
         dict(title="Dark Souls", console="X360", has_box=True, has_manual=False)),
        ("Metroid Dread for Switch, complete in box, I'd say an 8 out of 10",
         dict(console="NSW", has_box=True, has_manual=True, condition_score=8)),
        ("Pokemon Emerald for Game Boy Advance, CIB, condition 8",
         dict(console="GBA", has_box=True, has_manual=True, condition_score=8,
              canonical_title="Pokemon Emerald Version")),
        ("Super Mario Galaxy for Wii, no box, loose disc, scratched",
         dict(console="WII", has_box=False, notes="Scratches")),
        ("Zelda Ocarina of Time for N64, cart only",
         dict(console="N64", has_box=False, title="Zelda Ocarina of Time")),
        ("Gran Turismo for PS Vita, disc only, in good condition",
         dict(console="PSV", has_box=False, condition_score=7)),
        ("Halo 3 for Xbox 360, box only",
         dict(title="Halo 3", console="X360", has_game=False)),
        ("Sonic for Mega Drive, without the box and the manual",
         dict(console="MD", has_box=False, has_manual=False)),
        ("Mario Kart 8 for Switch, the box is missing",
         dict(console="NSW", has_box=False)),
        ("Bayonetta for Switch, the manual is not included, with the box",
         dict(has_manual=False, has_box=True)),
        ("Okami for PS2, doesn't have the manual, a little scratched",
         dict(title="Okami", console="PS2", has_manual=False, notes="Scratches")),
        ("Tetris for Game Boy, no instructions, I'd say a 6",
         dict(console="GB", has_manual=False, condition_score=6)),
        ("Dark Souls for Xbox 360 with box and manual, near mint",
         dict(has_box=True, has_manual=True, condition_score=9)),
        ("Resident Evil 4 for GameCube, in mint condition",
         dict(title="Resident Evil 4", console="GC", condition_score=10)),
        ("Dark Souls for Xbox 360, rated 8 out of 10",
         dict(title="Dark Souls", condition_score=8)),
        ("Zelda for Wii, it also comes with the poster",
         dict(title="Zelda", console="WII", has_extras=True)),
        ("Persona 5 Royal steelbook for PS5, sealed, Japanese version",
         dict(console="PS5", edition="Steelbook Edition", sealed=True, language="JAP")),
        ("The Last of Us for PS4, brand new and factory sealed",
         dict(title="The Last of Us", console="PS4", sealed=True, has_box=True, has_manual=True)),
        ("Metroid Prime for GameCube, never opened",
         dict(console="GC", sealed=True)),
        ("Fifa 23 for PS5, it's not sealed, already opened",
         dict(console="PS5", sealed=False)),
        ("Bloodborne GOTY for PS4, the case is damaged",
         dict(title="Bloodborne", edition="Game of the Year", notes="Box slightly ruined")),
        ("Dark Souls for PS3, game of the year edition, PAL",
         dict(edition="Game of the Year", language="PAL")),
        ("Super Mario Odyssey for Switch, limited edition, UK version",
         dict(edition="Limited Edition", language="UK")),
        ("Final Fantasy seven for PlayStation 1, American version, 7 out of 10",
         dict(brand="Final Fantasy", title="7", console="PS1", language="US", condition_score=7)),
        ("Pokemon Platinum for DS, complete",
         dict(title="Platinum", console="DS", edition="", has_manual=True)),
        ("Mario Kart 8 for Switch, two copies",
         dict(brand="Mario", title="Kart 8", console="NSW")),
    ],
)
def test_games(text, expected):
    item = one(text)
    assert item.kind == "game"
    for key, value in expected.items():
        assert getattr(item, key) == value, (key, getattr(item, key), value)


@pytest.mark.parametrize(
    "text,title",
    [
        ("The Legend of Zelda for Switch, complete", "The Legend of Zelda"),
        ("I have The Legend of Zelda: Breath of the Wild for Switch", "The Legend of Zelda: Breath of the Wild"),
        ("Legend of Zelda: Breath of the Wild for Switch, sealed", "Legend of Zelda: Breath of the Wild"),
        ("then I have The Last of Us Part II for PS4", "The Last of Us Part II"),
        ("No More Heroes for Wii, complete", "No More Heroes"),
        ("I have a Dark Souls for Xbox 360", "Dark Souls"),
    ],
)
def test_titles_with_articles_and_inner_words_survive(text, title):
    assert one(text).display_name == title


@pytest.mark.parametrize("text", [
    "and the manual is missing", "it has the box", "I'd say a 7", "the box is a bit damaged",
    "well, it's scratched", "it's in good condition",
])
def test_detail_only_sentences_have_no_title(text):
    assert not one(text).has_title


def test_multi_item_utterance_splits_on_connectives():
    items = extract("I have Sonic for Mega Drive and then I have Metroid Dread for Switch, complete", lang=EN)
    assert [i.console for i in items] == ["MD", "NSW"]
    assert items[1].has_box and items[1].has_manual and not items[0].has_manual


def test_multi_item_utterance_splits_on_sentences_and_next_is():
    items = extract("Dark Souls for Xbox 360 with the box. Next one is Bayonetta for Switch, sealed.", lang=EN)
    assert [i.title for i in items] == ["Dark Souls", "Bayonetta"]
    assert items[1].sealed and items[0].has_box


def test_abbreviation_does_not_split_a_title():
    assert split_segments("Super Mario Bros. 3 for NES. Then I have Zelda.", EN) == [
        "Super Mario Bros. 3 for NES", "Then I have Zelda"]


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Charizard card, first edition holo, number 4 out of 102, PSA 9",
         dict(title="Charizard", card_number="4/102", grade="PSA 9", variant="1st Edition Holo")),
        ("Pikachu reverse holo, set Jungle, in English, near mint",
         dict(title="Pikachu", variant="Reverse Holo", language="UK", set_name="jungle", notes="NM")),
        ("Blastoise shadowless card graded 8",
         dict(title="Blastoise", variant="Shadowless", grade="8")),
    ],
)
def test_cards(text, expected):
    assert looks_like_card(text, EN)
    item = one(text)
    assert item.kind == "card"
    for key, value in expected.items():
        assert getattr(item, key) == value, (key, getattr(item, key), value)


def test_conversation_merges_details_into_the_draft():
    conv, store = run(
        "I have Dark Souls for Xbox 360",
        "with the box",
        "but the manual is missing",
        "it's a little scratched, I'd say a 7",
    )
    d = conv.draft
    assert not store.items
    assert d.title == "Dark Souls" and d.console == "X360"
    assert d.has_box is True and d.has_manual is False
    assert d.condition_score == 7 and d.notes == "Scratches"


def test_correction_replaces_the_title_and_keeps_the_brand():
    conv, store = run("Then I have Pokemon Emerald, it's complete", "Actually, it's Ruby.")
    assert not store.items
    assert conv.draft.display_name == "Pokémon Ruby"
    assert conv.draft.canonical_title == "Pokemon Ruby Version"


def test_a_bare_no_is_not_a_title():
    conv, store = run("Dark Souls for Xbox 360", "No, it's complete")
    assert conv.draft.title == "Dark Souls" and conv.draft.has_manual is True


def test_new_title_saves_the_previous_one():
    conv, store = run("Halo for Xbox", "Zelda for Wii")
    assert [i.title for i in saved(store)] == ["Halo"]
    assert conv.draft.title == "Zelda"


def test_next_is_cue_starts_a_new_item():
    conv, store = run("Halo for Xbox with the box", "Next one is Zelda for Wii")
    assert [i.title for i in saved(store)] == ["Halo"]
    assert conv.draft.title == "Zelda"


def test_clone_on_another_console():
    conv, store = run("Dark Souls for Xbox 360 with the box", "I also have it for PS3, no manual")
    [first] = saved(store)
    assert first.console == "X360" and first.has_box is True
    assert conv.draft.title == "Dark Souls" and conv.draft.console == "PS3" and conv.draft.has_manual is False


def test_clone_keeps_the_console_when_only_the_region_changes():
    conv, store = run("Pokemon Ruby for Game Boy Advance", "I also have it in Japanese, no box")
    assert conv.draft.console == "GBA" and conv.draft.language == "JAP"


def test_another_copy_is_a_clone_without_polluting_the_title():
    conv, store = run("Halo for Xbox", "Another copy, loose")
    assert [i.title for i in saved(store)] == ["Halo"]
    assert conv.draft.title == "Halo" and conv.draft.has_box is False


def test_quantity():
    conv, _ = run("Two copies of Halo for Xbox")
    assert conv.draft.title == "Halo" and conv.draft.quantity == 2


def test_voice_commands():
    conv, store = run("Halo for Xbox", "save", "Zelda for Wii", "discard")
    assert [i.title for i in saved(store)] == ["Halo"] and conv.draft is None
    conv.hear("Metroid for GameCube")
    conv.hear("next one")
    assert [i.title for i in saved(store)] == ["Halo", "Metroid"]
    conv.hear("undo the last one")
    assert [i.title for i in saved(store)] == ["Halo"]
    conv.hear("reopen the last one")
    assert conv.draft is not None and conv.draft.title == "Halo"


def test_trailing_save_command():
    conv, store = run("Dark Souls for Xbox 360, complete, save")
    assert conv.draft is None and [i.title for i in saved(store)] == ["Dark Souls"]


def test_commands_need_short_utterances():
    assert match_command("Save the world for Xbox 360 with the box", EN) is None
    assert match_command("ok save it", EN) == "save"
    assert match_command("scratch that", EN) == "discard"
    assert match_command("undo last", EN) == "undo"
    assert match_command("reopen last", EN) == "reopen"
    assert match_command("next", EN) == "next"


def test_several_sentences_in_one_final():
    conv = Conversation(language="en")
    conv.hear("I have Dark Souls for Xbox 360 with the box. But the manual is missing. The case is a bit damaged. "
              "Then I have Pokemon Emerald for Game Boy Advance, it's complete.")
    conv.hear("I'd say 8 out of 10. Next one is Mario Kart World for Switch 2.")
    conv.hear("Brand new.")
    conv.flush()
    dark, emerald, mario = conv.store.items.values()
    assert [dark.console, emerald.console, mario.console] == ["X360", "GBA", "NSW2"]
    assert dark.has_manual is False and dark.notes == "Box slightly ruined"
    assert emerald.condition_score == 8
    assert mario.sealed is True and mario.condition_score is None


def test_questions_are_asked_in_english():
    item = one("Dark Souls for Xbox 360, English version, the manual")
    questions = build_questions(item, lang=EN)
    assert questions["language"]["instructions"] == EN.decider.game_language
    assert "manual" in questions["manual"]["instructions"].lower()
    assert all(not any(w in q["instructions"].lower() for w in ("scatola", "istruzioni")) for q in questions.values())


def test_refine_uses_the_english_questions():
    class Backend:
        name = "pplx:test"
        asked: dict = {}

        def decide(self, state, questions):
            Backend.asked = questions
            return {"sealed": {"type": "noul", "noul": 0.95}}

    item = one("Dark Souls for Xbox 360, still in the shrink wrap maybe")
    item.set("sealed", False, 0.2)
    refine(item, Backend(), lang=EN)
    assert Backend.asked["sealed"]["instructions"] == EN.decider.sealed


def test_new_item_prompt_is_english():
    class Backend:
        name = "pplx:test"
        state = ""

        def decide(self, state, questions):
            Backend.state = state
            return {"new_item": {"type": "noul", "noul": 0.9}}

    assert ask_new_item(Backend(), "Halo, XBOX", "Mario Galaxy", EN) == pytest.approx(0.9)
    assert "Halo, XBOX" in Backend.state and "Mario Galaxy" in Backend.state
    assert "cataloguing" in Backend.state


def test_draft_summary_is_english():
    item = one("Halo for Xbox with the box, no manual")
    assert summary(item, EN) == "Halo, XBOX, box: yes, manual: no"
    assert summary(one("with the box"), EN).startswith("(untitled)")


@pytest.mark.parametrize("phrase", ["found", "bought", "picked up", "grabbed", "received", "got"])
def test_acquisition_phrases_before_the_title_are_not_part_of_it(phrase):
    assert one(f"I {phrase} Dark Souls for Xbox 360").title == "Dark Souls"
