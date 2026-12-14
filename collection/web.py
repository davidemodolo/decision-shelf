from __future__ import annotations

import asyncio
import json
import queue
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, PlainTextResponse

from . import db
from .asr import Transcriber
from .conversation import DbStore
from .decider import LazyBackend
from .item import PACKAGING_LABELS, UnknownPackaging, resolve_packaging
from .languages import UnknownLanguage, available_languages, default_language, resolve_language
from .lexicon import CONSOLE_LABELS, EDITIONS, REGIONS, console_groups
from .pipeline import Session

STATIC = Path(__file__).resolve().parent / "static"

TRANSCRIBER = Transcriber()
BACKEND = LazyBackend()


def _load_in_background(load) -> None:
    """A failed load is not raised here: the status badges show it."""
    try:
        load()
    except Exception:  # noqa: BLE001
        pass


@asynccontextmanager
async def lifespan(_app: FastAPI):
    threading.Thread(target=_load_in_background, args=(TRANSCRIBER.load,), daemon=True).start()
    threading.Thread(target=_load_in_background, args=(BACKEND.load,), daemon=True).start()
    yield


app = FastAPI(title="decision-shelf", lifespan=lifespan)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/static/{path:path}")
def static_file(path: str) -> FileResponse:
    target = (STATIC / path).resolve()
    if not target.is_file() or STATIC not in target.parents:
        raise HTTPException(404, "not found")
    return FileResponse(target)


@app.get("/api/state")
def state() -> dict[str, Any]:
    with db.connection() as conn:
        return {
            "status": {"asr": TRANSCRIBER.status, "decider": BACKEND.name},
            "meta": {
                "consoles": CONSOLE_LABELS,
                "console_groups": console_groups(),
                "languages": REGIONS,
                "editions": list(EDITIONS),
            },
            "stats": db.stats(conn),
            "items": db.list_items(conn),
        }


@app.get("/api/languages")
def languages() -> dict[str, Any]:
    return {"default": default_language().code, "languages": available_languages()}


@app.get("/api/packaging")
def packaging() -> dict[str, Any]:
    """What a new draft assumes about box and manual until the speaker says otherwise."""
    return {
        "default": resolve_packaging(),
        "options": [{"code": code, "name": name} for code, name in PACKAGING_LABELS.items()],
    }


@app.post("/api/items")
def create_item(item: dict = Body(...)) -> dict[str, Any]:
    with db.connection() as conn:
        return {"id": db.insert(conn, item)}


@app.patch("/api/items/{item_id}")
def patch_item(item_id: int, changes: dict = Body(...)) -> dict[str, Any]:
    with db.connection() as conn:
        if db.get(conn, item_id) is None:
            raise HTTPException(404, "not found")
        db.update(conn, item_id, changes)
        return {"ok": True}


@app.delete("/api/items/{item_id}")
def remove_item(item_id: int) -> dict[str, Any]:
    with db.connection() as conn:
        db.delete(conn, item_id)
        return {"ok": True}


@app.get("/api/export.csv", response_class=PlainTextResponse)
def export_csv() -> str:
    out = Path(db.DB_PATH).parent / "collection_export.csv"
    with db.connection() as conn:
        db.export_csv(conn, out)
    return out.read_text(encoding="utf-8")


@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket, language: str | None = None, packaging: str | None = None) -> None:
    await websocket.accept()
    try:
        lang = resolve_language(language)
        assumed = resolve_packaging(packaging)
    except (UnknownLanguage, UnknownPackaging) as exc:
        code = "unknown_language" if isinstance(exc, UnknownLanguage) else "unknown_packaging"
        await websocket.send_json({"type": "error", "code": code, "message": str(exc)})
        await websocket.close(code=1008)
        return
    loop = asyncio.get_running_loop()
    outgoing: asyncio.Queue = asyncio.Queue()
    commands: queue.Queue = queue.Queue()

    def emit(event: dict) -> None:
        loop.call_soon_threadsafe(outgoing.put_nowait, event)

    session = Session(
        backend=BACKEND, on_event=emit, transcriber=TRANSCRIBER, store=DbStore(),
        language=lang, assumed_packaging=assumed,
    )
    conv = session.conversation

    def worker() -> None:
        while True:
            cmd = commands.get()
            if cmd is None:
                break
            kind, payload = cmd
            try:
                if kind == "audio":
                    session.feed(payload)
                elif kind == "stop":
                    session.flush()
                elif kind in {"commit", "discard", "undo"}:
                    name = {"commit": "save"}.get(kind, kind)
                    session.submit(lambda name=name: conv.command(name))
                elif kind == "reopen":
                    item_id = int(payload)
                    session.submit(lambda item_id=item_id: conv.reopen(item_id))
                elif kind == "edit":
                    changes = dict(payload or {})
                    session.submit(lambda changes=changes: conv.edit(changes))
            except Exception as exc:  # noqa: BLE001
                emit({"type": "error", "message": str(exc)})
        try:
            session.close()
        except Exception:  # noqa: BLE001
            pass

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    emit({"type": "hello", **session.status()})

    async def sender() -> None:
        while True:
            event = await outgoing.get()
            if event is None:
                return
            try:
                await websocket.send_json(event)
            except Exception:  # noqa: BLE001
                return

    send_task = asyncio.create_task(sender())
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break
            data = message.get("bytes")
            if data:
                commands.put(("audio", data))
                continue
            text = message.get("text")
            if not text:
                continue
            try:
                payload = json.loads(text)
            except json.JSONDecodeError:
                continue
            ptype = payload.get("type")
            if ptype in {"stop", "commit", "discard", "undo"}:
                commands.put((ptype, None))
            elif ptype == "reopen":
                commands.put(("reopen", payload.get("id")))
            elif ptype == "edit":
                commands.put(("edit", payload.get("changes", {})))
    except WebSocketDisconnect:
        pass
    finally:
        commands.put(None)
        await outgoing.put(None)
        send_task.cancel()


def main(host: str = "127.0.0.1", port: int = 8765) -> None:
    import uvicorn

    uvicorn.run(app, host=host, port=port, log_level="warning")
