"""Streaming speech-to-text with faster-whisper.

The growing segment is re-decoded every few hundred milliseconds to show partial drafts.
"""

from __future__ import annotations

import glob
import os
import threading
from typing import Any

import numpy as np

from .languages import Language, default_language

SAMPLE_RATE = 16000
#: Proper nouns only: on noise Whisper repeats its prompt, and any other words would reach the model as speech.
WHISPER_PROMPT = (
    "PlayStation, PS2, PS Vita, Xbox 360, Nintendo Switch, Game Boy Advance, Nintendo DS, 3DS, "
    "GameCube, Wii U, Mega Drive, Dreamcast, Pokémon."
)

# ctranslate2 needs cuDNN/cuBLAS at load time; the copies shipped with torch are preloaded.
_LIBS_READY = False


def _preload_cuda_libs() -> None:
    global _LIBS_READY
    if _LIBS_READY:
        return
    _LIBS_READY = True
    try:
        import ctypes

        import torch  # noqa: F401

        torch_dir = os.path.dirname(torch.__file__)
        candidates = [
            os.path.join(torch_dir, "lib"),
            *glob.glob(os.path.join(os.path.dirname(torch_dir), "nvidia", "*", "lib")),
        ]
        wanted = ("cudnn", "cublas", "cudart", "cuda")
        for directory in candidates:
            if not os.path.isdir(directory):
                continue
            for lib in sorted(glob.glob(os.path.join(directory, "lib*"))):
                if any(w in os.path.basename(lib) for w in wanted):
                    try:
                        ctypes.CDLL(lib, mode=ctypes.RTLD_GLOBAL)
                    except OSError:
                        pass
    except Exception:
        pass


def is_prompt_echo(text: str) -> bool:
    """Whisper repeating its prompt on near-silence; "Xbox 360" alone is legitimate, a run of several names is not."""
    t = text.strip(" .!?…").lower()
    return not t or (t in WHISPER_PROMPT.lower() and ("," in t or len(t.split()) >= 4))


class Transcriber:
    """Lazy, thread-safe faster-whisper model wrapper."""

    def __init__(
        self,
        model: str | None = None,
        device: str | None = None,
        compute_type: str | None = None,
    ) -> None:
        self.model_name = model or os.environ.get("COLLECTION_ASR_MODEL", "large-v3-turbo")
        self.device = device or os.environ.get("COLLECTION_ASR_DEVICE", "auto")
        self.compute_type = compute_type or os.environ.get("COLLECTION_ASR_COMPUTE", "")
        self._model = None
        self._lock = threading.Lock()
        self._load_lock = threading.Lock()
        self._error: str | None = None

    def load(self):
        with self._load_lock:
            return self._load_once()

    def _load_once(self):
        if self._model is not None or self._error:
            return self._model
        _preload_cuda_libs()
        from faster_whisper import WhisperModel  # noqa: PLC0415

        attempts = []
        if self.device in {"auto", "cuda"}:
            attempts.append(("cuda", self.compute_type or "float16"))
        if self.device in {"auto", "cpu"}:
            attempts.append(("cpu", self.compute_type or "int8"))

        for device, compute in attempts:
            try:
                self._model = WhisperModel(self.model_name, device=device, compute_type=compute)
                self.device = device
                self.compute_type = compute
                return self._model
            except Exception as exc:  # noqa: BLE001
                self._error = f"{device}: {exc}"
                continue
        return None

    @property
    def status(self) -> str:
        """Never loads the model, so a status request does not wait for it."""
        if self._model is not None:
            return f"{self.model_name} ({self.device}, {self.compute_type})"
        return f"unavailable ({self._error})" if self._error else "loading…"

    def transcribe(self, pcm: np.ndarray, language: Language | None = None) -> str:
        """The model is shared; only the language passed to Whisper varies per call."""
        language = language or default_language()
        model = self.load()
        if model is None or pcm.size < SAMPLE_RATE // 4:
            return ""
        with self._lock:
            segments, _info = model.transcribe(
                pcm.astype(np.float32),
                language=language.code,
                beam_size=1,
                best_of=1,
                temperature=0.0,
                condition_on_previous_text=False,
                initial_prompt=WHISPER_PROMPT,
                vad_filter=False,
                without_timestamps=True,
            )
            text = " ".join(
                s.text.strip() for s in segments if getattr(s, "no_speech_prob", 0.0) < 0.6
            ).strip()
        return "" if is_prompt_echo(text) else text

