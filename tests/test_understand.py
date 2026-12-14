"""What one sentence becomes, given the model's answers."""

from __future__ import annotations

from collection.item import Item
from collection.understand import FIELD_QUESTIONS, INTENT_QUESTIONS, NOT_SAID, SPAN_MIN, read

from fake_model import ScriptedModel


def test_every_choice_offers_not_said_so_the_model_never_has_to_invent():
    for question in (*FIELD_QUESTIONS.values(), *INTENT_QUESTIONS.values()):
        if question["type"] == "choice":
            assert NOT_SAID in question["criteria"]


def test_answers_become_typed_values():
    model = ScriptedModel({"Dark Souls per Xbox 360, completo, 8 su 10, due copie": {
        "about": "new", "title": "Dark Souls", "console": "X360", "has_box": "yes", "has_manual": "no",
        "condition_score": "8", "quantity": "2",
    }})
    reading = read(model, "Dark Souls per Xbox 360, completo, 8 su 10, due copie", None)
    values = {k: v for k, (v, _conf) in reading.fields.items()}
    assert reading.about == "new"
    assert values == {"title": "Dark Souls", "console": "X360", "has_box": True, "has_manual": False,
                      "condition_score": 8, "quantity": 2}


def test_not_said_answers_leave_the_field_out():
    reading = read(ScriptedModel({"Metroid Dread": {"about": "new", "title": "Metroid Dread"}}), "Metroid Dread", None)
    assert set(reading.fields) == {"title"}


def test_a_sentence_about_no_game_carries_no_fields():
    """Asked about "salva" alone, the field questions return it as a title."""
    model = ScriptedModel({"salva": {"about": NOT_SAID, "command": "save", "title": "salva", "language": "ITA"}})
    reading = read(model, "salva", Item(title="Dark Souls"))
    assert reading.command == "save" and reading.fields == {}


def test_the_field_questions_see_the_sentence_alone_and_the_intent_questions_also_see_the_draft():
    model = ScriptedModel()
    draft = Item()
    draft.set("title", "Dark Souls", 1.0)
    read(model, "completo", draft)
    fields_request, intent_request = model.requests
    assert fields_request["state"] == "completo"
    assert "Dark Souls" in intent_request["state"] and intent_request["state"].endswith("New sentence: completo")


class _Spans:
    name = "spans"

    def __init__(self, spans):
        self.spans = spans

    def ask(self, requests):
        return [{q: {"spans": self.spans} if spec["type"] == "locate" else {"choice": "new" if q == "about" else NOT_SAID}
                 for q, spec in r["questions"].items()} for r in requests]


def test_the_best_title_span_wins_and_weak_spans_are_ignored():
    spans = [{"text": "Layton", "score": 0.4}, {"text": "professor Layton, il paese dei misteri", "score": 0.9}]
    assert read(_Spans(spans), "x", None).fields["title"] == ("professor Layton, il paese dei misteri", 0.9)
    assert "title" not in read(_Spans([{"text": "x", "score": SPAN_MIN - 0.01}]), "x", None).fields


def test_notes_keep_every_strong_span():
    spans = [{"text": "scatola rovinata", "score": 0.8}, {"text": "graffio sul disco", "score": 0.6}]
    assert read(_Spans(spans), "x", None).fields["notes"][0] == "scatola rovinata; graffio sul disco"
