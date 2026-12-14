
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
from .decider import LazyBackend, get_backend
from .conversation import DbStore
from .languages import UnknownLanguage, available_languages, default_language, get_language
from .lexicon import CONSOLE_LABELS, EDITIONS, LANGUAGES, console_groups
from .pipeline import Session

STATIC = Path(__file__).resolve().parent / "static"

TRANSCRIBER = Transcriber()
BACKEND = LazyBackend(lambda: get_backend(auto=True))



@asynccontextmanager
async def lifespan(_app: FastAPI):
    threading.Thread(target=TRANSCRIBER._load, daemon=True).start()
    threading.Thread(target=BACKEND.warm, daemon=True).start()
    yield


app = FastAPI(title="decision-shelf", lifespan=lifespan)


def _conn():
    return db.connect()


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
    conn = _conn()
    try:
        return {
            "status": {
                "asr": TRANSCRIBER.status,
                "decider": getattr(BACKEND, "name", "off"),
            },
            "meta": {
                "consoles": CONSOLE_LABELS,
                "console_groups": console_groups(),
                "languages": LANGUAGES,
                "editions": list(EDITIONS),
            },
            "stats": db.stats(conn),
            "items": db.list_items(conn),
        }
    finally:
        conn.close()


@app.get("/api/languages")
def languages() -> dict[str, Any]:
    return {"default": default_language().code, "languages": available_languages()}


@app.post("/api/items")
def create_item(item: dict = Body(...)) -> dict[str, Any]:
    conn = _conn()
    try:
        item_id = db.insert(conn, item)
        return {"id": item_id}
    finally:
        conn.close()


@app.patch("/api/items/{item_id}")
def patch_item(item_id: int, changes: dict = Body(...)) -> dict[str, Any]:
    conn = _conn()
    try:
        if db.get(conn, item_id) is None:
            raise HTTPException(404, "not found")
        db.update(conn, item_id, changes)
        return {"ok": True}
    finally:
        conn.close()


@app.delete("/api/items/{item_id}")
def remove_item(item_id: int) -> dict[str, Any]:
    conn = _conn()
    try:
        db.delete(conn, item_id)
        return {"ok": True}
    finally:
        conn.close()


@app.get("/api/export.csv", response_class=PlainTextResponse)
def export_csv() -> str:
    conn = _conn()
    try:
        out = Path(db.DB_PATH).parent / "collection_export.csv"
        db.export_csv(conn, out)
        return out.read_text(encoding="utf-8")
    finally:
        conn.close()





@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket, language: str | None = None) -> None:
    await websocket.accept()
    try:
        lang = get_language(language) if language else default_language()
    except UnknownLanguage as exc:
        await websocket.send_json({"type": "error", "code": "unknown_language", "message": str(exc)})
        await websocket.close(code=1008)
        return
    loop = asyncio.get_running_loop()
    outgoing: asyncio.Queue = asyncio.Queue()
    commands: queue.Queue = queue.Queue()

    def emit(event: dict) -> None:
        loop.call_soon_threadsafe(outgoing.put_nowait, event)

    session = Session(
        on_event=emit, transcriber=TRANSCRIBER, backend=BACKEND, store=DbStore(), language=lang,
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
                elif kind == "text":
                    session.push_text(payload)
                elif kind == "stop":
                    session.flush()
                elif kind == "commit":
                    session.submit(lambda: conv.command("save"))
                elif kind == "discard":
                    session.submit(lambda: conv.command("discard"))
                elif kind == "undo":
                    session.submit(lambda: conv.command("undo"))
                elif kind == "reopen":
                    item_id = int(payload)
                    session.submit(lambda: (conv.reopen(item_id), conv.command("noop")))
                elif kind == "edit":
                    changes = dict(payload or {})
                    session.submit(lambda: conv.edit(changes))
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
            if ptype == "text":
                commands.put(("text", payload.get("text", "")))
            elif ptype in {"stop", "commit", "discard", "undo"}:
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
