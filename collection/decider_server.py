"""Tiny HTTP front end for pplx-decider-flash, which ships only as a Python package.

Run ``python -m collection.decider_server --port 8780`` and set ``COLLECTION_DECIDER=http://127.0.0.1:8780``.
"""

from __future__ import annotations

import argparse
import os
import threading

from fastapi import Body, FastAPI, HTTPException

app = FastAPI(title="pplx-decider")
_MODEL = None
_LOCK = threading.Lock()


def _model():
    global _MODEL
    if _MODEL is not None:
        return _MODEL
    with _LOCK:
        if _MODEL is not None:
            return _MODEL
        try:
            from pplx_decider import Decider  # type: ignore  # noqa: PLC0415
        except ImportError as exc:  # pragma: no cover
            raise HTTPException(
                503,
                "pplx_decider not installed: pip install <checkpoint>/source "
                "(needs an HF token with access to the repo).",
            ) from exc
        from .decider import DEFAULT_MODEL, MODE_ENV, resolve_checkpoint

        name = os.environ.get("COLLECTION_DECIDER_MODEL", DEFAULT_MODEL)
        device = os.environ.get("COLLECTION_DECIDER_DEVICE", "cuda")
        mode = os.environ.get(MODE_ENV, "isolated")
        _MODEL = Decider.from_pretrained(resolve_checkpoint(name), device=device, mode=mode)
        return _MODEL


@app.get("/health")
def health() -> dict:
    try:
        _model()
        return {"ok": True}
    except HTTPException as exc:
        return {"ok": False, "detail": exc.detail}


@app.post("/v1/systemone")
def systemone(payload: dict = Body(...)) -> dict:
    state = payload.get("state", "")
    questions = payload.get("questions", {})
    if not questions:
        return {"answers": {}}
    model = _model()
    response = model.decide({"state": state, "questions": questions})
    return {"answers": response.get("answers", response)}


def main() -> None:
    import uvicorn

    p = argparse.ArgumentParser()
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8780)
    args = p.parse_args()
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
