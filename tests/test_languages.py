"""Language registry, default selection and isolation between packs."""

from __future__ import annotations

import json

import numpy as np
import pytest

from collection import cli, pipeline, titles
from collection.asr import Transcriber, is_hallucination
from collection.conversation import Conversation, MemoryStore, match_command
from collection.decider import NullBackend
from collection.extract import extract
from collection.languages import (
    LANGUAGE_ENV,
    ENGLISH,
    ITALIAN,
    UnknownLanguage,
    available_languages,
    default_language,
    get_language,
)


def test_registry_lists_both_packs():
    assert [(entry["code"], entry["name"]) for entry in available_languages()] == [("it", "Italiano"), ("en", "English")]


@pytest.mark.parametrize("pack", [ITALIAN, ENGLISH])
def test_registry_exposes_what_the_ui_shows(pack):
    entry = next(e for e in available_languages() if e["code"] == pack.code)
    assert entry["example_sentence"] == pack.example_sentence
    assert entry["voice_hints"] == list(pack.voice_hints)
    assert pack.example_sentence and pack.voice_hints


@pytest.mark.parametrize("code,pack", [("it", ITALIAN), ("en", ENGLISH), ("EN", ENGLISH), (" it ", ITALIAN),
                                       ("en-US", ENGLISH), ("en_GB", ENGLISH)])
def test_get_language_is_forgiving_about_case_and_region(code, pack):
    assert get_language(code) is pack


@pytest.mark.parametrize("code", ["xx", "", None, "english", "klingon"])
def test_unknown_language_is_a_clear_value_error(code):
    with pytest.raises(ValueError, match="unknown language") as err:
        get_language(code)
    assert isinstance(err.value, UnknownLanguage)
    assert "it" in str(err.value) and "en" in str(err.value)


def test_default_is_italian_without_configuration(monkeypatch):
    monkeypatch.delenv(LANGUAGE_ENV, raising=False)
    assert default_language() is ITALIAN


def test_default_follows_the_environment_on_every_call(monkeypatch):
    monkeypatch.setenv(LANGUAGE_ENV, "en")
    assert default_language() is ENGLISH
    monkeypatch.setenv(LANGUAGE_ENV, "it")
    assert default_language() is ITALIAN


def test_invalid_default_fails_loudly(monkeypatch):
    monkeypatch.setenv(LANGUAGE_ENV, "zz")
    with pytest.raises(UnknownLanguage):
        default_language()


def test_default_language_drives_functions_called_without_one(monkeypatch):
    monkeypatch.setenv(LANGUAGE_ENV, "en")
    [item] = extract("Dark Souls for Xbox 360 without the manual")
    assert item.title == "Dark Souls" and item.has_manual is False
    assert match_command("save") == "save"
    monkeypatch.setenv(LANGUAGE_ENV, "it")
    assert match_command("save") is None and match_command("salva") == "save"


@pytest.mark.parametrize("pack", [ITALIAN, ENGLISH], ids=lambda p: p.code)
def test_every_pack_is_complete(pack):
    assert pack.whisper_language == pack.code
    assert set(pack.region_labels) == set(ITALIAN.region_labels)
    assert set(pack.cues) == set(ITALIAN.cues)
    assert {name for name, _ in pack.commands} == {"undo", "reopen", "discard", "save", "next"}
    assert pack.whisper_prompt and pack.number_words and pack.title_small_words
    assert "{summary}" in pack.decider.new_item_state and "{text}" in pack.decider.new_item_state
    assert {r.field for r in pack.rules} >= {
        "has_box", "has_manual", "has_extras", "sealed", "has_game", "edition", "language",
        "condition_score", "notes",
    }


def test_packs_do_not_share_spoken_words():
    assert "senza" not in ENGLISH.stopwords and "the" not in ITALIAN.stopwords
    assert ITALIAN.whisper_prompt != ENGLISH.whisper_prompt


@pytest.mark.parametrize("english,italian", [
    ("save", "salva"), ("next one", "prossimo"), ("discard", "scarta"),
    ("undo last", "annulla l'ultimo"), ("reopen last", "riapri l'ultimo"),
])
def test_commands_belong_to_their_pack(english, italian):
    assert match_command(english, ENGLISH) and match_command(italian, ENGLISH) is None
    assert match_command(italian, ITALIAN) and match_command(english, ITALIAN) is None


def test_english_details_are_not_understood_by_the_italian_pack():
    [item] = extract("Dark Souls for Xbox 360, without the manual", lang=ITALIAN)
    assert "has_manual" not in item.decisions
    [item] = extract("Dark Souls for Xbox 360, without the manual", lang=ENGLISH)
    assert item.has_manual is False


def test_italian_details_are_not_understood_by_the_english_pack():
    [item] = extract("Dark Souls per Xbox 360, senza manuale", lang=ENGLISH)
    assert "has_manual" not in item.decisions
    [item] = extract("Dark Souls per Xbox 360, senza manuale", lang=ITALIAN)
    assert item.has_manual is False


def test_console_words_follow_the_pack():
    assert extract("Zelda per PC", lang=ITALIAN)[0].console == "PC"
    assert extract("Zelda for PC", lang=ENGLISH)[0].console == "PC"
    assert extract("Zelda per Playstation due", lang=ITALIAN)[0].console == "PS2"
    assert extract("Zelda for Playstation two", lang=ENGLISH)[0].console == "PS2"
    assert extract("Zelda for Playstation two", lang=ITALIAN)[0].console is None
    assert extract("Zelda per Playstation due", lang=ENGLISH)[0].console is None


def test_number_words_follow_the_pack():
    assert extract("Final Fantasy sette per Playstation 1", lang=ITALIAN)[0].title == "7"
    assert extract("Final Fantasy seven for Playstation 1", lang=ENGLISH)[0].title == "7"
    assert extract("Final Fantasy seven for Playstation 1", lang=ITALIAN)[0].title.startswith("Seven")


def test_title_aliases_follow_the_pack():
    assert "smeraldo" in titles.aliases(ITALIAN) and "smeraldo" not in titles.aliases(ENGLISH)
    assert "pokemon emerald" in titles.aliases(ENGLISH) and "pokemon emerald" not in titles.aliases(ITALIAN)
    assert "dread" in titles.aliases(ITALIAN) and "dread" in titles.aliases(ENGLISH)
    assert extract("Pokémon Smeraldo", lang=ITALIAN)[0].canonical_title == "Pokemon Emerald Version"
    assert extract("Pokemon Emerald", lang=ENGLISH)[0].canonical_title == "Pokemon Emerald Version"


def test_conversation_fixes_its_language_at_creation(monkeypatch):
    monkeypatch.setenv(LANGUAGE_ENV, "it")
    english = Conversation(store=MemoryStore(), language="en")
    monkeypatch.setenv(LANGUAGE_ENV, "en")
    italian = Conversation(store=MemoryStore(), language="it")
    english.hear("Halo for Xbox")
    english.hear("save")
    italian.hear("Halo per Xbox")
    italian.hear("salva")
    assert len(english.store.items) == 1 and len(italian.store.items) == 1
    default = Conversation(store=MemoryStore())
    assert default.language is ENGLISH


def test_conversation_rejects_an_unknown_language():
    with pytest.raises(UnknownLanguage):
        Conversation(language="xx")


@pytest.mark.parametrize("text,lang,expected", [
    ("Thanks for watching!", ENGLISH, True),
    ("Thank you.", ENGLISH, True),
    ("Sottotitoli e revisione a cura di QTSS", ITALIAN, True),
    ("Thanks for watching!", ITALIAN, False),
    ("Sottotitoli e revisione a cura di QTSS", ENGLISH, False),
    ("Zelda for Switch", ENGLISH, False),
])
def test_whisper_hallucinations_are_per_language(text, lang, expected):
    assert is_hallucination(text, lang=lang) is expected


class _Segment:
    text = " Dark Souls for Xbox 360 "
    no_speech_prob = 0.0


class _RecordingModel:
    def __init__(self):
        self.languages = []

    def transcribe(self, _pcm, language, **_kwargs):
        self.languages.append(language)
        return [_Segment()], None


def test_one_whisper_model_serves_every_language():
    transcriber = Transcriber()
    model = _RecordingModel()
    transcriber._load = lambda: model
    pcm = np.zeros(16000, dtype=np.float32)
    transcriber.transcribe(pcm, language=ENGLISH)
    transcriber.transcribe(pcm, language=ITALIAN)
    transcriber.transcribe(pcm, language=get_language("en"))
    assert model.languages == ["en", "it", "en"]


class _NoVad:
    def __init__(self, *_a, **_k):
        pass

    def set_min_silence(self, _ms):
        pass

    def reset(self):
        pass


class _FakeTranscriber:
    status = "fake"

    def __init__(self):
        self.calls = []

    def transcribe(self, _pcm, prompt=None, language=None):
        self.calls.append((language.code, prompt))
        return "Dark Souls for Xbox 360, the manual is missing"


def _session(monkeypatch, language):
    monkeypatch.setattr(pipeline, "Vad", _NoVad)
    transcriber = _FakeTranscriber()
    session = pipeline.Session(
        transcriber=transcriber, backend=NullBackend(), store=MemoryStore(), threaded=False, language=language,
    )
    return session, transcriber


def test_session_runs_everything_in_its_language(monkeypatch):
    session, transcriber = _session(monkeypatch, "en")
    session.push_text("Dark Souls for Xbox 360, the manual is missing")
    assert session.language is ENGLISH and session.conversation.language is ENGLISH
    assert session.conversation.draft.has_manual is False
    session._run(("final", 1, np.ones(16000, dtype=np.float32)))
    assert transcriber.calls[0][0] == "en"
    assert transcriber.calls[0][1] == ENGLISH.whisper_prompt
    assert session.status()["language"] == "en"


def test_session_defaults_to_the_configured_language(monkeypatch):
    monkeypatch.setenv(LANGUAGE_ENV, "en")
    session, _ = _session(monkeypatch, None)
    assert session.language is ENGLISH
    monkeypatch.setenv(LANGUAGE_ENV, "it")
    assert session.language is ENGLISH


def test_cli_parse_takes_a_language(capsys, monkeypatch):
    monkeypatch.delenv(LANGUAGE_ENV, raising=False)
    assert cli.main(["parse", "--json", "-l", "en", "Dark Souls for Xbox 360, without the manual"]) == 0
    [item] = json.loads(capsys.readouterr().out)
    assert item["has_manual"] is False and item["console"] == "X360"


def test_cli_language_defaults_to_the_environment(capsys, monkeypatch):
    monkeypatch.setenv(LANGUAGE_ENV, "en")
    cli.main(["parse", "--json", "Dark Souls for Xbox 360, without the manual"])
    [item] = json.loads(capsys.readouterr().out)
    assert item["has_manual"] is False
    monkeypatch.setenv(LANGUAGE_ENV, "it")
    cli.main(["parse", "--json", "--language", "it", "Dark Souls per Xbox 360, senza manuale"])
    [item] = json.loads(capsys.readouterr().out)
    assert item["has_manual"] is False


def test_cli_rejects_an_unknown_language(capsys):
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["parse", "-l", "xx", "Halo"])
    assert exit_info.value.code == 2
    assert "unknown language" in capsys.readouterr().err


@pytest.mark.parametrize("pack", [ITALIAN, ENGLISH])
def test_the_first_five_voice_hints_are_real_commands(pack):
    from collection.conversation import match_command

    assert all(match_command(hint, pack) for hint in pack.voice_hints[:5])
