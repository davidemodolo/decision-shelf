"""The model is required: when it cannot load, every caller hears why."""

from __future__ import annotations

import pytest

from collection.decider import LazyBackend, LocalBackend, ModelUnavailable
from collection.item import Item


def test_a_missing_model_says_how_to_get_it(tmp_path):
    with pytest.raises(ModelUnavailable, match="download-model"):
        LocalBackend(tmp_path / "nowhere")


def test_a_failed_load_is_reported_not_hidden():
    def broken():
        raise ImportError("No module named 'PIL'")

    backend = LazyBackend(broken)
    assert backend.name == "loading…"
    with pytest.raises(ModelUnavailable, match="PIL"):
        backend.ask([])
    assert backend.name == "error: No module named 'PIL'"
    with pytest.raises(ModelUnavailable):
        backend.ask([])


def test_a_weaker_source_never_overwrites_a_stronger_one():
    item = Item()
    item.set("console", "PS3", 1.0, "user")
    assert not item.set("console", "X360", 0.9, "voice")
    assert not item.set("console", "X360", 0.9, "catalog")
    item.set("language", "ITA", 0.8, "catalog")
    assert item.set("language", "PAL", 0.9, "voice")
    assert (item.console, item.language) == ("PS3", "PAL")
