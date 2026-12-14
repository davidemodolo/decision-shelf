"""The decision model (pplx-decider-flash): answers bounded questions and locates verbatim spans, never writes text."""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Protocol

ROOT = Path(__file__).resolve().parent.parent
MODEL_REPO = "perplexity-ai/pplx-decider-flash-v1.3"
#: The Locate adapter verifies the base files' hashes; later revisions ship a tokenizer it was not trained on.
MODEL_REVISION = "ae5d96aa6de2d36f6e4a1c886fe8347445c4be8b"
MODEL_ENV = "COLLECTION_DECIDER_MODEL"
DEVICE_ENV = "COLLECTION_DECIDER_DEVICE"
MODE_ENV = "COLLECTION_DECIDER_MODE"
#: Spans below this are dropped by the model; callers apply their own, stricter threshold.
SPAN_CUTOFF = 0.1


class ModelUnavailable(RuntimeError):
    pass


class Backend(Protocol):
    name: str

    def ask(self, requests: list[dict]) -> list[dict[str, dict]]:
        """Answer each ``{"state", "questions"}`` request; one answers dict per request."""
        ...


def model_dir() -> Path:
    configured = os.environ.get(MODEL_ENV)
    if configured:
        path = Path(configured)
        return path if path.is_absolute() else ROOT / path
    return ROOT / "models" / MODEL_REPO.split("/")[1]


def download_model() -> Path:
    from huggingface_hub import snapshot_download  # noqa: PLC0415

    target = model_dir()
    snapshot_download(MODEL_REPO, revision=MODEL_REVISION, local_dir=str(target))
    return target


class LocalBackend:
    """Runs the model in-process on the GPU."""

    def __init__(self, path: Path | None = None) -> None:
        path = path or model_dir()
        if not path.is_dir():
            raise ModelUnavailable(f"model not found in {path}: run `python -m collection download-model`")
        try:
            from pplx_decider import Decider  # noqa: PLC0415
        except ImportError as exc:
            raise ModelUnavailable(f"pplx_decider is not installed: {exc}") from exc
        mode = os.environ.get(MODE_ENV, "isolated")
        self._decider = Decider.from_pretrained(str(path), device=os.environ.get(DEVICE_ENV, "cuda"), mode=mode)
        self.name = f"{path.name}:{mode}"
        self.ask([{"state": "warm up", "questions": {"word": {"type": "locate", "instructions": "A word"}}}])
        self._decider.locate.cutoff = SPAN_CUTOFF

    def ask(self, requests: list[dict]) -> list[dict[str, dict]]:
        if not requests:
            return []
        return [response["answers"] for response in self._decider.decide(requests)]


class LazyBackend:
    """Loads the model in the background so the server starts at once; a failed load is reported, never hidden."""

    def __init__(self, factory=LocalBackend) -> None:
        self._factory = factory
        self._backend: Backend | None = None
        self._error: str | None = None
        self._lock = threading.Lock()

    @property
    def name(self) -> str:
        if self._backend is not None:
            return self._backend.name
        return f"error: {self._error}" if self._error else "loading…"

    def load(self) -> Backend:
        with self._lock:
            if self._error is not None:
                raise ModelUnavailable(self._error)
            if self._backend is None:
                try:
                    self._backend = self._factory()
                except Exception as exc:
                    self._error = str(exc) or type(exc).__name__
                    raise ModelUnavailable(self._error) from exc
        return self._backend

    def ask(self, requests: list[dict]) -> list[dict[str, dict]]:
        return self.load().ask(requests)
