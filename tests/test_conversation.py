"""The running draft: what each understood sentence does to it and to the saved items."""

from __future__ import annotations

from collection.conversation import Conversation, MemoryStore

from fake_model import ScriptedModel

SCRIPT = {
    "Dark Souls per Xbox 360": {"about": "new", "title": "Dark Souls", "console": "X360"},
    "completo": {"about": "details", "has_box": "yes", "has_manual": "yes"},
    "anzi per PS3": {"about": "details", "console": "PS3"},
    "Spyro per PlayStation": {"about": "new", "title": "Spyro", "console": "PS1"},
    "ce l'ho anche per PS4": {"about": "copy", "console": "PS4"},
    "Tekken 3 per PlayStation, salva": {"about": "new", "title": "Tekken 3", "console": "PS1", "command": "save"},
    "per GameCube": {"about": "details", "console": "GC"},
    "senza manuale": {"about": "details", "has_manual": "no"},
    "salva": {"command": "save"},
    "scarta": {"command": "discard"},
    "annulla l'ultimo": {"command": "undo"},
    "riapri l'ultimo": {"command": "reopen"},
    "Sottotitoli a cura di QTSS": {},
}


def conversation(**script):
    events: list[dict] = []
    store = MemoryStore()
    conv = Conversation(backend=ScriptedModel({**SCRIPT, **script}), store=store, on_event=events.append)
    return conv, store, events


def saved_titles(store):
    return [item.title for item in store.items.values()]


def test_details_build_up_one_draft():
    conv, store, _ = conversation()
    conv.hear("Dark Souls per Xbox 360")
    conv.hear("completo")
    assert (conv.draft.title, conv.draft.console, conv.draft.has_box, conv.draft.has_manual) == \
        ("Dark Souls", "X360", True, True)
    assert store.items == {}


def test_a_later_sentence_corrects_an_earlier_one():
    conv, _, _ = conversation()
    conv.hear("Dark Souls per Xbox 360")
    conv.hear("anzi per PS3")
    assert conv.draft.console == "PS3"


def test_a_new_game_saves_the_previous_one():
    conv, store, events = conversation()
    conv.hear("Dark Souls per Xbox 360")
    conv.hear("Spyro per PlayStation")
    assert saved_titles(store) == ["Dark Souls"]
    assert conv.draft.title == "Spyro"
    assert [e["reason"] for e in events if e["type"] == "saved"] == ["new_item"]


def test_another_copy_keeps_the_title_and_takes_the_new_platform():
    conv, store, _ = conversation()
    conv.hear("Dark Souls per Xbox 360")
    conv.hear("ce l'ho anche per PS4")
    assert saved_titles(store) == ["Dark Souls"]
    assert (conv.draft.title, conv.draft.console) == ("Dark Souls", "PS4")


def test_a_command_at_the_end_of_a_description_applies_after_it():
    conv, store, _ = conversation()
    conv.hear("Tekken 3 per PlayStation, salva")
    assert [(i.title, i.console) for i in store.items.values()] == [("Tekken 3", "PS1")]
    assert conv.draft is None


def test_voice_commands():
    conv, store, _ = conversation()
    conv.hear("Dark Souls per Xbox 360")
    conv.hear("salva")
    assert saved_titles(store) == ["Dark Souls"] and conv.draft is None
    conv.hear("riapri l'ultimo")
    assert conv.draft.title == "Dark Souls" and conv.draft_id is not None
    conv.hear("annulla l'ultimo")
    assert store.items == {} and conv.draft is None
    conv.hear("Spyro per PlayStation")
    conv.hear("scarta")
    assert store.items == {} and conv.draft is None


def test_a_reopened_item_is_updated_not_duplicated():
    conv, store, _ = conversation()
    conv.hear("Dark Souls per Xbox 360")
    conv.hear("salva")
    conv.hear("riapri l'ultimo")
    conv.hear("completo")
    conv.hear("salva")
    [item] = store.items.values()
    assert item.has_box and item.has_manual


def test_noise_changes_nothing():
    conv, store, _ = conversation()
    conv.hear("Dark Souls per Xbox 360")
    conv.hear("Sottotitoli a cura di QTSS")
    assert conv.draft.title == "Dark Souls" and conv.draft.transcript == "Dark Souls per Xbox 360"
    assert store.items == {}


def test_what_you_edit_is_never_overwritten_by_voice():
    conv, _, _ = conversation()
    conv.hear("Dark Souls per Xbox 360")
    conv.edit({"console": "PS3"})
    conv.hear("per GameCube")
    assert conv.draft.console == "PS3"


def test_a_draft_without_title_is_not_saved():
    conv, store, events = conversation()
    conv.hear("completo")
    conv.hear("salva")
    assert store.items == {}
    assert [e["reason"] for e in events if e["type"] == "discarded"] == ["missing_title"]


def test_partial_transcripts_preview_without_changing_or_saving_anything():
    conv, store, events = conversation()
    conv.hear("Dark Souls per Xbox 360")
    conv.hear("Spyro per PlayStation", final=False)
    assert conv.draft.title == "Dark Souls" and store.items == {}
    preview = events[-1]
    assert preview["final"] is False and preview["draft"]["title"] == "Spyro"
    assert [i["title"] for i in preview["will_save"]] == ["Dark Souls"]


def test_partial_commands_are_not_executed():
    conv, store, _ = conversation()
    conv.hear("Dark Souls per Xbox 360")
    conv.hear("salva", final=False)
    assert conv.draft is not None and store.items == {}


def test_a_reopened_item_can_still_be_corrected_by_voice(tmp_path, monkeypatch):
    """Saved values come back as spoken ones, not as edits, so the voice can still change them."""
    from collection.conversation import DbStore

    monkeypatch.setenv("COLLECTION_DATA", str(tmp_path))
    conv = Conversation(backend=ScriptedModel(SCRIPT), store=DbStore())
    conv.hear("Dark Souls per Xbox 360")
    conv.hear("salva")
    conv.hear("riapri l'ultimo")
    conv.hear("anzi per PS3")
    assert conv.draft.console == "PS3"


def test_box_and_manual_are_assumed_until_said_otherwise():
    conv, _, _ = conversation()
    conv.hear("Dark Souls per Xbox 360")
    assert (conv.draft.has_box, conv.draft.has_manual) == (True, True)
    assert conv.draft.decisions["has_box"].source == "assumed"
    conv.hear("senza manuale")
    assert (conv.draft.has_box, conv.draft.has_manual) == (True, False)


def test_another_copy_starts_from_the_assumption_too():
    conv, _, _ = conversation()
    conv.hear("Dark Souls per Xbox 360")
    conv.hear("senza manuale")
    conv.hear("ce l'ho anche per PS4")
    assert conv.draft.has_manual is True


def test_what_is_assumed_can_be_configured():
    for packaging, expected in (("box", (True, None)), ("none", (None, None))):
        conv = Conversation(backend=ScriptedModel(SCRIPT), assumed_packaging=packaging)
        conv.hear("Dark Souls per Xbox 360")
        said = tuple(getattr(conv.draft, f) if f in conv.draft.decisions else None for f in ("has_box", "has_manual"))
        assert said == expected


def _db_conversation(tmp_path, monkeypatch):
    from collection.conversation import DbStore

    monkeypatch.setenv("COLLECTION_DATA", str(tmp_path))
    return Conversation(backend=ScriptedModel(SCRIPT), store=DbStore())


def test_a_reopened_item_keeps_who_set_each_field(tmp_path, monkeypatch):
    conv = _db_conversation(tmp_path, monkeypatch)
    conv.hear("Dark Souls per Xbox 360")
    conv.edit({"has_extras": True})
    conv.hear("salva")
    conv.hear("riapri l'ultimo")
    sources = {name: d.source for name, d in conv.draft.decisions.items()}
    assert sources == {"title": "voice", "console": "voice", "has_extras": "user",
                       "has_box": "assumed", "has_manual": "assumed"}


def test_an_edit_still_wins_over_voice_after_reopening(tmp_path, monkeypatch):
    conv = _db_conversation(tmp_path, monkeypatch)
    conv.hear("Dark Souls per Xbox 360")
    conv.edit({"has_manual": True})
    conv.hear("salva")
    conv.hear("riapri l'ultimo")
    conv.hear("senza manuale")
    assert conv.draft.has_manual is True
