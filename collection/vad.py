"""Voice activity detection (Silero VAD, ONNX runtime)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from .asr import SAMPLE_RATE

FRAME = 512  # 32 ms at 16 kHz, required by Silero v5


@dataclass
class VadEvent:
    kind: str  # "start" | "end"
    sample: int


class Vad:
    def __init__(
        self,
        threshold: float = 0.5,
        min_silence_ms: int = 520,
        speech_pad_ms: int = 240,
    ) -> None:
        from silero_vad import VADIterator, load_silero_vad  # noqa: PLC0415

        self._model = load_silero_vad(onnx=True)
        self._it = VADIterator(
            self._model,
            threshold=threshold,
            sampling_rate=SAMPLE_RATE,
            min_silence_duration_ms=min_silence_ms,
            speech_pad_ms=speech_pad_ms,
        )
        self._fed = 0

    def feed(self, frame: np.ndarray) -> VadEvent | None:
        import torch  # noqa: PLC0415

        self._fed += len(frame)
        result = self._it(torch.from_numpy(frame), return_seconds=False)
        if not result:
            return None
        if "start" in result:
            return VadEvent("start", int(result["start"]))
        if "end" in result:
            return VadEvent("end", int(result["end"]))
        return None

    def set_min_silence(self, ms: int) -> None:
        """Pause needed to close a segment; can change mid-utterance."""
        self._it.min_silence_samples = SAMPLE_RATE * ms / 1000

    def reset(self) -> None:
        """Only between streams: sample counts restart from zero."""
        self._it.reset_states()

    @property
    def fed(self) -> int:
        return self._fed
