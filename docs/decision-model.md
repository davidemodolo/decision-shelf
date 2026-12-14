# Decision model

The router auto-detects the checkpoint: **if `models/pplx-decider-flash-v1.3/`
exists, `./run.sh` loads it at startup** and the header badge shows
`pplx:pplx-decider-flash-v1.3:isolated`. Otherwise it runs rules-only.

To set it up on a machine (`.env` is read automatically, see `.env.example`):

```bash
.venv/bin/python -c "from huggingface_hub import snapshot_download as d; d('perplexity-ai/pplx-decider-flash-v1.3', local_dir='models/pplx-decider-flash-v1.3')"
uv pip install --python .venv/bin/python --no-deps ./models/pplx-decider-flash-v1.3/source
```

Env switches (`.env` or shell):

| var | default | meaning |
|---|---|---|
| `COLLECTION_DECIDER` | auto | `local` / `off` / `http://127.0.0.1:8780` |
| `COLLECTION_DECIDER_MODE` | `isolated` | all questions in one pass (fast); `separate` = one pass per question |
| `COLLECTION_ASR_MODEL` | `large-v3-turbo` | any faster-whisper model |
| `COLLECTION_ASR_DEVICE` | auto | `cuda` / `cpu` |

Measured on an RTX 3090, BF16): **35–150 ms** per decision pass (35 ms for the
yes/no "new object?" question, ~150 ms for the 80-way console choice), ~11 GB
VRAM total with Whisper.

`flash-linear-attention` (in `requirements.txt`) gives the linear-attention
layers Triton kernels instead of the reference PyTorch path: ~30% faster
decisions. The first run compiles the kernels (~30 s, once); they are cached
in `~/.triton/cache` and the server's background warm-up absorbs the rest.
`causal-conv1d` is not installed: it needs an `nvcc` matching torch's CUDA
(13.2; the system has 12.4), so the PyTorch fallback warning is expected.

Standalone server, if you prefer the process split:

```bash
.venv/bin/python -m collection.decider_server --port 8780
COLLECTION_DECIDER=http://127.0.0.1:8780 .venv/bin/python -m collection serve
```

Note that stock `llama-server` does **not** speak this checkpoint's protocol
(`joint-chunked-readout-v1`, protocol v4); the GGUF build needs a custom
runtime, so the Python package is the pragmatic path.

One design consequence worth knowing: packaging questions (`box`, `manual`,
`extras`, `sealed`) are only asked to the model when the sentence actually
mentions them (`CUES` in `decider.py`). Without a cue the model answers the
*prior*: given a bare "Metroid Dread per Switch" it confidently invented
`sealed: true`. With no evidence the field stays unknown and the UI marks it.
