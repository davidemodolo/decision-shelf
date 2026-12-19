# Decision model

The app needs `pplx-decider-flash-v1.3` on an NVIDIA GPU: there is no mode
without it. If it cannot load, the header badge shows the error (for example
`error: model not found in …`) instead of hiding it.

## Setup

```bash
.venv/bin/python -m collection download-model
uv pip install --python .venv/bin/python --no-deps ./models/pplx-decider-flash-v1.3/source
```

`download-model` fetches the checkpoint at a **pinned revision**
(`MODEL_REVISION` in `collection/decider.py`): the first revision that ships
the Locate adapter and its inference code (`pplx-decider` 0.5.0). Earlier
revisions have no Locate at all (the server reports
`type must be 'choice', 'noul' or 'score'`); later ones ship a `tokenizer.json`
that the adapter was not trained on, and it refuses to load on them. After
changing the revision, download again and reinstall `source/` (and rebuild the
Docker image, which installs it at build time). Its dependencies (`torchvision`, `pillow`) are
in `requirements.txt`, because the package is installed with `--no-deps`.

| var | default | meaning |
|---|---|---|
| `COLLECTION_DECIDER_MODEL` | `models/pplx-decider-flash-v1.3` | checkpoint folder |
| `COLLECTION_DECIDER_DEVICE` | `cuda` | torch device |
| `COLLECTION_DECIDER_MODE` | `isolated` | `isolated` reads the sentence once for all questions; `separate` is ~2.5x slower here |

## What it is asked

All questions live in `collection/understand.py`:

* **Locate** (verbatim spans): the title, and defects for the notes.
* **Choice**: platform (all ~80, in one question), language or region, box,
  manual, extras, sealed, edition, condition score, copies. Each has a
  `not_said` option, and descriptions carry definitions ("a complete copy has
  box and manual"), not word lists.
* **Intent**: what the sentence is about, and which command it gives.
* **Catalogue**: which of 8 retrieved games is the one you named (`titles.py`).

## Measuring it

```bash
.venv/bin/python -m collection parse "Ho trovato il professor Layton, il paese dei misteri, in italiano, completo"
.venv/bin/python -m collection eval     # tests/eval/sentences.jsonl
```

`eval` scores the model on labelled sentences and prints every miss. On an RTX
3090: 160 of 162 checks right on the 46 sentences in the set (7 of them real
dictation), median 580 ms per sentence. Add the sentences you actually say to the set: it is how a change to
a question is judged.

Measured costs per call: the platform question alone ~150 ms (82 options), the
other fields ~30 ms each, the two intent questions ~65 ms. The two requests are
sent one after the other, not batched: batching pads the short one to the long
one and costs ~200 ms more. The `fast=True` path of the package was only ~25%
faster here and disables Locate, so it is not used.

Notes:

* Stock `llama-server` cannot run this checkpoint (custom protocol); the Python
  package is the way to run it.
* `causal-conv1d` is not installed (it needs an `nvcc` matching torch's CUDA),
  so the PyTorch fallback warning is expected. `flash-linear-attention` gives
  ~30% faster decisions; the first run compiles its kernels (~30 s, cached).
