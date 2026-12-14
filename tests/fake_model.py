"""A scripted stand-in for the decision model, so tests run without a GPU.

Each sentence maps to what the model should understand of it, e.g.
``{"about": "new", "title": "Dark Souls", "console": "X360", "has_box": "yes", "command": "save"}``.
Anything not scripted is answered "not said".
"""

from __future__ import annotations

from collection.understand import NOT_SAID


def _choice(value: str, conf: float = 0.9) -> dict:
    return {"choice": value, "confidence": conf, "probabilities": {value: conf}}


class ScriptedModel:
    name = "scripted"

    def __init__(self, script: dict[str, dict] | None = None, catalog: dict[str, str] | None = None) -> None:
        self.script = script or {}
        self.catalog = catalog or {}   # spoken title -> catalogue title the model picks
        self.requests: list[dict] = []

    def ask(self, requests: list[dict]) -> list[dict[str, dict]]:
        self.requests.extend(requests)
        return [self._answer(r["state"], r["questions"]) for r in requests]

    def _answer(self, state: str, questions: dict[str, dict]) -> dict[str, dict]:
        if "game" in questions:
            return {"game": self._pick_game(state, questions["game"]["criteria"])}
        sentence = state.split("New sentence: ", 1)[-1]
        script = self.script.get(sentence, {})
        answers = {}
        for qid, question in questions.items():
            value = script.get(qid)
            if question["type"] == "locate":
                spans = [] if value is None else [
                    {"start": sentence.find(value), "end": sentence.find(value) + len(value), "text": value, "score": 0.9}
                ]
                answers[qid] = {"spans": spans}
            else:
                answers[qid] = _choice(str(value) if value is not None else NOT_SAID)
        return answers

    def _pick_game(self, state: str, criteria: dict[str, str]) -> dict:
        spoken = state.split("Spoken title: ", 1)[1].split("\n")[0]
        wanted = self.catalog.get(spoken)
        for code, label in criteria.items():
            if wanted and label.startswith(wanted + " ("):
                return _choice(code)
        return _choice(NOT_SAID)
