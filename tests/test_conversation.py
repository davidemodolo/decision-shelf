"""Hands-free session: the draft must survive pauses and split on new titles."""

from __future__ import annotations

from collection.conversation import Conversation, MemoryStore, match_command


def run(*utterances, backend=None):
    store = MemoryStore()
    events: list[dict] = []
    conv = Conversation(store=store, backend=backend, on_event=events.append)
    for u in utterances:
        conv.hear(u)
    return conv, store, events


def saved(store):
    return list(store.items.values())


def test_details_after_a_pause_go_to_the_same_draft():
    conv, store, _ = run(
        "Ho una copia di Dark Souls 1 per Xbox 360",
        "con la scatola",
        "ma mancano le istruzioni",
        "è un po' graffiato, direi un 7",
    )
    assert not store.items
    d = conv.draft
    assert d.title == "Dark Souls 1" and d.console == "X360"
    assert d.has_box is True and d.has_manual is False
    assert d.condition_score == 7 and "Graffi" in d.notes


def test_new_title_saves_the_previous_one():
    conv, store, events = run(
        "Dark Souls per Xbox 360 con scatola",
        "Pokémon Smeraldo completo, 8 su 10",
    )
    [first] = saved(store)
    assert first.title == "Dark Souls" and first.has_box
    assert conv.draft.title == "Smeraldo"
    assert any(e["type"] == "saved" and e["reason"] == "new_item" for e in events)


def test_correction_replaces_the_title_instead_of_splitting():
    conv, store, _ = run("Pokémon Smeraldo completo", "anzi, è Pokémon Rubino")
    assert not store.items
    assert conv.draft.title == "Rubino" and conv.draft.has_box


def test_console_correction_without_title_stays_on_the_draft():
    conv, store, _ = run("Final Fantasy sette per Playstation 1", "no aspetta, è per PS3")
    assert not store.items
    assert conv.draft.console == "PS3"


def test_second_copy_on_another_console_is_a_new_item_with_the_same_title():
    conv, store, _ = run(
        "Pokémon Rubino per Game Boy Advance completo",
        "ce l'ho anche in giapponese senza scatola",
    )
    [first] = saved(store)
    assert first.has_box
    assert conv.draft.title == "Rubino" and conv.draft.language == "JAP"
    assert conv.draft.has_box is False


def test_voice_commands():
    conv, store, _ = run("Metroid Dread per Switch sigillato", "salva")
    assert [i.title for i in saved(store)] == ["Dread"] and conv.draft is None

    conv, store, _ = run("Metroid Dread per Switch", "scarta")
    assert not store.items and conv.draft is None

    conv, store, _ = run("Metroid Dread per Switch", "Zelda per Wii", "salva", "annulla l'ultimo")
    assert [i.title for i in saved(store)] == ["Dread"]


def test_trailing_save_command():
    conv, store, _ = run("Metroid Dread per Switch senza manuale, salva")
    [item] = saved(store)
    assert item.has_manual is False and conv.draft is None


def test_commands_need_short_utterances():
    assert match_command("salva") == "save"
    assert match_command("ok salvalo") == "save"
    assert match_command("annulla l'ultimo") == "undo"
    assert match_command("prossimo") == "next"
    assert match_command("Salva il mondo per Xbox 360 con la scatola") is None


def test_flush_saves_and_drafts_without_title_are_dropped():
    conv, store, events = run("per Xbox 360 con scatola")
    conv.flush()
    assert not store.items
    assert any(e["type"] == "discarded" for e in events)

    conv, store, _ = run("Halo per Xbox")
    conv.flush()
    assert [i.title for i in saved(store)] == ["Halo"]


def test_late_title_fills_an_untitled_draft():
    conv, store, _ = run("per Xbox 360 con scatola", "è Dark Souls")
    assert not store.items
    assert conv.draft.title == "Dark Souls" and conv.draft.has_box


def test_ambiguous_title_asks_the_model():
    class Fake:
        name = "fake"
        asked = 0

        def decide(self, state, questions):
            if "new_item" in questions:
                Fake.asked += 1
                return {"new_item": {"type": "noul", "noul": 0.1}}
            return {}

    conv, store, _ = run("Super Mario Galaxy per Wii", "Super Mario Galaxy 2", backend=Fake())
    # numbers differ -> clearly a different game, no model needed
    assert len(store.items) == 1 and Fake.asked == 0

    conv, store, _ = run("Super Mario Galaxy per Wii", "Mario Galaxy Wii edizione", backend=Fake())
    assert not store.items


def test_preview_does_not_change_state():
    conv, store, events = run("Dark Souls per Xbox 360")
    conv.hear("Metroid Dread per Swi", final=False)
    assert conv.draft.title == "Dark Souls" and not store.items
    preview = events[-1]
    assert preview["final"] is False and preview["will_save"]


def test_user_edits_win_over_later_inferences():
    conv, _, _ = run("Dark Souls per Xbox 360")
    conv.edit({"language": "ITA"})
    conv.hear("con scatola")
    assert conv.draft.language == "ITA" and conv.draft.has_box


def test_one_final_with_several_sentences_splits_details_correctly():
    from collection.conversation import Conversation
    c = Conversation()
    c.hear("Ho una copia di Dark Souls per Xbox 360 con la scatola. Ma...")
    c.hear("Ma mancano le istruzioni. La scatola è un po' rovinata. "
           "Poi lo Pokémon Smeraldo per Game Boy Advance è completo.")
    c.hear("Direi 8 su 10. Il prossimo è Mario Kart World per Switch 2.")
    c.hear("Sigilato.")
    c.flush()
    items = list(c.store.items.values())
    assert [i.console for i in items] == ["X360", "GBA", "NSW2"]
    dark, smeraldo, mario = items
    assert dark.has_manual is False and dark.notes == "Box slightly ruined"
    assert smeraldo.condition_score == 8 and smeraldo.notes == ""
    assert mario.sealed is True and mario.condition_score is None


def test_lone_capitalised_word_is_not_a_new_game():
    from collection.conversation import Conversation
    c = Conversation()
    c.hear("Metroid Dread per Switch")
    c.hear("Bellissimo.")
    c.flush()
    assert len(c.store.items) == 1


def test_abbreviation_does_not_split_title():
    from collection.extract import split_segments
    assert split_segments("Super Mario Bros. 3 per NES. Poi ho Zelda.") == [
        "Super Mario Bros. 3 per NES", "Poi ho Zelda"]


# ── regressions from the logic review (2026-12-07) ───────────────────


class _PushyModel:
    """A model that is very sure about the wrong console."""
    name = "pplx:test"

    def decide(self, state, questions):
        out = {}
        if "console" in questions:
            out["console"] = {"type": "choice", "choice": "PS3", "confidence": 0.99}
        if "new_item" in questions:
            out["new_item"] = {"type": "noul", "noul": 0.1}
        return out


def test_model_never_overrides_a_spoken_console():
    conv, _, _ = run("Dark Souls per Xbox 360", "Dark Souls, quello con la mappa", backend=_PushyModel())
    assert conv.draft.console == "X360"


def test_same_title_on_another_console_is_another_copy():
    conv, store, _ = run("Dark Souls per Xbox 360 con scatola", "Dark Souls per PS3 senza manuale")
    [first] = saved(store)
    assert first.console == "X360" and first.has_manual is False and "has_manual" not in first.decisions
    assert conv.draft.console == "PS3" and conv.draft.has_manual is False


def test_second_copy_keeps_the_console():
    conv, store, _ = run("Pokémon Rubino per Game Boy Advance", "Ce l'ho anche in giapponese, senza scatola")
    assert conv.draft.console == "GBA" and conv.draft.language == "JAP"


def test_correction_keeps_the_brand():
    conv, _, _ = run("Poi ho Pokémon Smeraldo, è completo", "Anzi, è Rubino.")
    assert conv.draft.display_name == "Pokémon Rubino"
    assert conv.draft.canonical_title == "Pokemon Ruby Version"


def test_undo_deletes_the_last_saved_item_not_the_draft():
    conv, store, _ = run("Halo per Xbox", "Zelda per Wii", "Metroid per GameCube", "annulla l'ultimo")
    assert [i.title for i in saved(store)] == ["Halo"]
    assert conv.draft.title == "Metroid"


def test_undo_skips_items_already_deleted_from_the_ui():
    conv, store, _ = run("Halo per Xbox", "Zelda per Wii", "Metroid per GameCube")
    store.delete(2)  # the toast's "Annulla" deletes by id
    conv.hear("annulla l'ultimo")
    assert not store.items


def test_lone_brand_is_the_title():
    conv, _, _ = run("Metroid per GameCube")
    assert conv.draft.display_name == "Metroid"
