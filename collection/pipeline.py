"""Streaming session: audio in, live draft items out.

The audio thread only runs the VAD, while the ASR thread owns the GPU: finals are transcribed in order, partials are a single slot that newer audio overwrites, so slow decoding never builds a backlog.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Any, Callable

import numpy as np

from .asr import SAMPLE_RATE, Transcriber
from .conversation import Conversation, DbStore, Store, item_to_dict  # noqa: F401
from .decider import Backend, get_backend
from .languages import Language, resolve_language
from .vad import FRAME, Vad

PARTIAL_EVERY = 0.40   # seconds of new audio between partial decodes (minimum)
MAX_SEGMENT = 14.0     # force a cut after this long (the next segment starts right away)
LONG_SEGMENT = 6.0     # after this long, a shorter pause is enough to close the segment
SILENCE_MS = 520       # normal end-of-utterance pause
SHORT_SILENCE_MS = 260 # pause that closes a segment already longer than LONG_SEGMENT
TAIL = int(0.30 * SAMPLE_RATE)  # keep the last syllable VAD may clip


class Session:
    def __init__(
        self,
        on_event: Callable[[dict], None] | None = None,
        transcriber: Transcriber | None = None,
        backend: Backend | None = None,
        use_model: bool = True,
        store: Store | None = None,
        threaded: bool = True,
        language: Language | str | None = None,
    ) -> None:
        self.language = resolve_language(language)
        self.on_event = on_event or (lambda _e: None)
        self.transcriber = transcriber or Transcriber()
        self.backend = backend if backend is not None else (get_backend() if use_model else None)
        self.conversation = Conversation(
            store=store, backend=self.backend, on_event=self._emit, language=self.language,
        )
        self.vad = Vad(min_silence_ms=SILENCE_MS)
        self.lock = threading.Lock()

        # audio state (audio thread, under self.lock)
        self.buf = np.zeros(0, dtype=np.float32)
        self.dropped = 0           # samples trimmed from the front of buf
        self.pos = 0               # next frame to feed to the VAD (index into buf)
        self.speech_start: int | None = None
        self.in_speech = False
        self.seg_id = 0
        self.last_partial_req = 0

        # ASR jobs (handed to the ASR thread)
        self._cv = threading.Condition()
        self._finals: deque[tuple] = deque()
        self._partial: tuple[int, np.ndarray] | None = None
        self._closed_seg = 0       # highest seg_id already finalised
        self._decode_s = 0.15      # moving estimate of one partial decode
        self._busy = False
        self._stop = False
        self.last_partial_text = ""

        self.threaded = threaded
        self._thread: threading.Thread | None = None
        if threaded:
            self._thread = threading.Thread(target=self._asr_loop, name="asr", daemon=True)
            self._thread.start()

    def feed(self, pcm: np.ndarray | bytes) -> None:
        if isinstance(pcm, (bytes, bytearray)):
            pcm = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
        pcm = np.asarray(pcm, dtype=np.float32).reshape(-1)
        if pcm.size == 0:
            return

        with self.lock:
            self.buf = np.concatenate([self.buf, pcm])
            while self.pos + FRAME <= len(self.buf):
                frame = self.buf[self.pos: self.pos + FRAME]
                event = self.vad.feed(frame)
                self.pos += FRAME

                if event is not None:
                    # VAD sample counts are absolute (never reset mid-stream)
                    idx = min(self.pos, max(0, event.sample - self.dropped))
                    if event.kind == "start" and not self.in_speech:
                        self._start(idx)
                    elif event.kind == "end" and self.in_speech:
                        self._end(idx)

                if self.in_speech:
                    length = self.pos - (self.speech_start or 0)
                    self.vad.set_min_silence(
                        SHORT_SILENCE_MS if length > LONG_SEGMENT * SAMPLE_RATE else SILENCE_MS
                    )
                    if length > MAX_SEGMENT * SAMPLE_RATE:
                        self._cut()
                    else:
                        self._maybe_partial()
            self._trim()
        if not self.threaded:
            self._drain()

    def _start(self, idx: int) -> None:
        self.in_speech = True
        self.speech_start = idx
        self.seg_id += 1
        self.last_partial_req = idx
        self.on_event({"type": "speech_start"})

    def _end(self, idx: int, emit: bool = True) -> None:
        start = self.speech_start or 0
        end = min(len(self.buf), max(idx, start) + TAIL)
        self._push_final(self.buf[start:end].copy())
        self.in_speech = False
        self.speech_start = None
        self.vad.set_min_silence(SILENCE_MS)
        if emit:
            self.on_event({"type": "speech_end"})

    def _cut(self) -> None:
        start = self.speech_start or 0
        self._push_final(self.buf[start: self.pos].copy())
        self.speech_start = self.pos
        self.seg_id += 1
        self.last_partial_req = self.pos

    def _maybe_partial(self) -> None:
        gap = max(PARTIAL_EVERY, 1.5 * self._decode_s) * SAMPLE_RATE
        if self.pos - self.last_partial_req < gap or self._busy:
            return
        audio = self.buf[(self.speech_start or 0): self.pos]
        if audio.size < SAMPLE_RATE * 0.45:
            return
        self.last_partial_req = self.pos
        with self._cv:
            self._partial = (self.seg_id, audio.copy())
            self._cv.notify()

    def _push_final(self, audio: np.ndarray) -> None:
        with self._cv:
            self._finals.append(("final", self.seg_id, audio))
            self._partial = None
            self._closed_seg = self.seg_id
            self._cv.notify()

    def _trim(self) -> None:
        keep = int(SAMPLE_RATE * 2)
        if self.in_speech:
            keep = max(keep, (self.pos - (self.speech_start or 0)) + SAMPLE_RATE)
        excess = len(self.buf) - keep
        if excess <= 0:
            return
        self.buf = self.buf[excess:]
        self.dropped += excess
        self.pos -= excess
        self.last_partial_req = max(0, self.last_partial_req - excess)
        if self.speech_start is not None:
            self.speech_start = max(0, self.speech_start - excess)

    def _next_job(self, block: bool) -> tuple | None:
        with self._cv:
            while True:
                if self._finals:
                    return self._finals.popleft()
                if self._partial is not None:
                    seg, audio = self._partial
                    self._partial = None
                    if seg > self._closed_seg:
                        self._busy = True
                        return ("partial", seg, audio)
                    continue
                if self._stop or not block:
                    return None
                self._cv.wait()

    def _asr_loop(self) -> None:
        while True:
            job = self._next_job(block=True)
            if job is None:
                return
            self._run(job)

    def _drain(self) -> None:
        while (job := self._next_job(block=False)) is not None:
            self._run(job)

    def _run(self, job: tuple) -> None:
        kind = job[0]
        try:
            if kind == "partial":
                _, seg, audio = job
                started = time.perf_counter()
                text = self.transcriber.transcribe(audio, prompt=self._prompt(), language=self.language)
                elapsed = time.perf_counter() - started
                self._decode_s = 0.7 * self._decode_s + 0.3 * elapsed
                if seg <= self._closed_seg or not text or text == self.last_partial_text:
                    return
                self.last_partial_text = text
                self.conversation.hear(text, final=False)
            elif kind == "final":
                _, _seg, audio = job
                started = time.perf_counter()
                text = self.transcriber.transcribe(audio, prompt=self._prompt(), language=self.language) if audio.size else ""
                asr_ms = (time.perf_counter() - started) * 1000
                self.last_partial_text = ""
                if not text:
                    self._emit_draft_refresh()
                    return
                started = time.perf_counter()
                self.conversation.hear(text, final=True)
                self.on_event({
                    "type": "timing",
                    "asr_ms": round(asr_ms, 1),
                    "decide_ms": round((time.perf_counter() - started) * 1000, 1),
                    "audio_s": round(audio.size / SAMPLE_RATE, 1),
                })
            elif kind == "flush":
                self.conversation.flush(reason=job[1])
            elif kind == "call":
                job[1]()
        except Exception as exc:  # noqa: BLE001
            self.on_event({"type": "error", "message": f"{kind}: {exc}"})
        finally:
            if kind == "partial":
                self._busy = False

    def _emit_draft_refresh(self) -> None:
        self.conversation.command("noop")

    def submit(self, fn: Callable[[], None]) -> None:
        with self._cv:
            self._finals.append(("call", fn))
            self._cv.notify()
        if not self.threaded:
            self._drain()

    def push_text(self, text: str) -> None:
        self.submit(lambda: self.conversation.hear(text, final=True))

    def flush(self, reason: str = "stop") -> None:
        with self.lock:
            if self.in_speech:
                self._end(self.pos)
            self.vad.reset()
            self.buf = np.zeros(0, dtype=np.float32)
            self.pos = 0
            self.dropped = 0
            self.last_partial_req = 0
        with self._cv:
            self._finals.append(("flush", reason))
            self._cv.notify()
        if not self.threaded:
            self._drain()

    def close(self, timeout: float = 30.0) -> None:
        self.flush(reason="disconnect")
        with self._cv:
            self._stop = True
            self._cv.notify()
        if self._thread is not None:
            self._thread.join(timeout)

    def _prompt(self) -> str:
        """Proper nouns only: on noise Whisper repeats its prompt, and any other words would land in the draft."""
        return self.language.whisper_prompt

    def _emit(self, event: dict) -> None:
        self.on_event(event)

    def status(self) -> dict[str, Any]:
        return {
            "language": self.language.code,
            "asr": self.transcriber.status,
            "decider": getattr(self.backend, "name", "off"),
            "speaking": self.in_speech,
            "draft": item_to_dict(self.conversation.draft) if self.conversation.draft else None,
        }
