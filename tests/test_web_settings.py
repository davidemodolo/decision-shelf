"""Web contract for the session settings: spoken language and assumed packaging, as endpoints and /ws query parameters."""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx2")

from fastapi.testclient import TestClient  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402

from collection import web  # noqa: E402
from collection.item import PACKAGING_ENV  # noqa: E402
from collection.languages import LANGUAGE_ENV  # noqa: E402


class _FakeSession:
    created: list = []

    def __init__(self, on_event=None, language=None, assumed_packaging=None, **_kwargs):
        self.language = language
        self.packaging = assumed_packaging
        self.conversation = object()
        _FakeSession.created.append(self.language.code)

    def status(self):
        return {"language": self.language.code, "packaging": self.packaging, "asr": "fake", "decider": "fake", "speaking": False, "draft": None}

    def close(self):
        pass


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(web, "Session", _FakeSession)
    _FakeSession.created = []
    monkeypatch.delenv(LANGUAGE_ENV, raising=False)
    monkeypatch.delenv(PACKAGING_ENV, raising=False)
    return TestClient(web.app)


def test_languages_endpoint(client, monkeypatch):
    body = client.get("/api/languages").json()
    assert body["default"] == "it"
    assert [(l["code"], l["name"]) for l in body["languages"]] == [("it", "Italiano"), ("en", "English")]
    monkeypatch.setenv(LANGUAGE_ENV, "en")
    assert client.get("/api/languages").json()["default"] == "en"


def test_websocket_takes_the_language_from_the_query(client):
    with client.websocket_connect("/ws?language=en") as ws:
        assert ws.receive_json()["language"] == "en"
    assert _FakeSession.created == ["en"]


def test_websocket_falls_back_to_the_default_language(client, monkeypatch):
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["language"] == "it"
    monkeypatch.setenv(LANGUAGE_ENV, "en")
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["language"] == "en"
    assert _FakeSession.created == ["it", "en"]


def test_websocket_rejects_an_unknown_language_cleanly(client):
    with client.websocket_connect("/ws?language=xx") as ws:
        event = ws.receive_json()
        assert event["type"] == "error" and event["code"] == "unknown_language"
        assert "xx" in event["message"]
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 1008
    assert _FakeSession.created == []


def test_packaging_endpoint(client, monkeypatch):
    body = client.get("/api/packaging").json()
    assert body["default"] == "complete"
    assert [o["code"] for o in body["options"]] == ["complete", "box", "none"]
    monkeypatch.setenv(PACKAGING_ENV, "box")
    assert client.get("/api/packaging").json()["default"] == "box"


def test_websocket_takes_the_assumed_packaging_from_the_query(client, monkeypatch):
    with client.websocket_connect("/ws?packaging=none") as ws:
        assert ws.receive_json()["packaging"] == "none"
    monkeypatch.setenv(PACKAGING_ENV, "box")
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["packaging"] == "box"


def test_websocket_rejects_an_unknown_packaging_cleanly(client):
    with client.websocket_connect("/ws?packaging=maybe") as ws:
        event = ws.receive_json()
        assert event["type"] == "error" and event["code"] == "unknown_packaging"
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 1008
    assert _FakeSession.created == []
