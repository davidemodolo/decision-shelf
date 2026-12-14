# Running it

Everything personal or generated lives in `data/` (`COLLECTION_DATA` to move
it): `collection.db`, `catalog.db`, exports.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt

# once: the decision model (see "Decision model")
.venv/bin/python -m collection download-model
uv pip install --python .venv/bin/python --no-deps ./models/pplx-decider-flash-v1.3/source

# once: every console game from Wikidata → data/catalog.db (~30 min; restart the
# server after it; a console that failed can be fetched again: catalog PS2)
.venv/bin/python -m collection catalog

# web app (mic + live drafts + library)
.venv/bin/python -m collection serve          # → http://127.0.0.1:8765 (or ./run.sh)
```

## With Docker

Needs the NVIDIA Container Toolkit and the checkpoint in `models/` (its
`source/` is installed into the image at build).

```bash
docker compose up -d --build          # → http://localhost:8765
docker compose logs -f
```

* Image: `python:3.12-slim` + the exact versions in `requirements.lock`. Nothing
  heavy or personal is baked in. Volumes: `./data` → `/data` (collection,
  catalogue, exports, compiled GPU kernels), `./models` read-only,
  `~/.cache/huggingface` → Whisper weights (`HF_CACHE=…` to change it).
* Runs as your user (`UID`/`GID`, default 1000), so `./data` stays yours.
* Catalogue inside Docker: `docker compose run --rm decision-shelf python -m collection catalog`.
* Port published on `127.0.0.1` only: browsers allow the microphone on
  `localhost`; from another device you need HTTPS in front.
* `.env` is passed as environment, never copied into the image.

## CLI

```bash
.venv/bin/python -m collection parse "Dark Souls per Xbox 360, con scatola, senza istruzioni"
.venv/bin/python -m collection eval              # score the model on tests/eval/sentences.jsonl
.venv/bin/python -m collection export out.csv
.venv/bin/python -m collection stats
```

`parse` and `eval` load the model, so they need the GPU.
