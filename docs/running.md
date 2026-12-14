# Running it

## Run it

Everything personal or generated lives in `data/` (`COLLECTION_DATA` to move
it): `collection.db`, `catalog.db`, exports.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt


# once: every console game from Wikidata → data/catalog.db (~30 min; restart the
# server after it; a console that failed can be fetched again: catalog PS2)
.venv/bin/python -m collection catalog          # or only some: catalog PS2 GBA

# web app (mic + live drafts + library)
.venv/bin/python -m collection serve          # → http://127.0.0.1:8765
```

### With Docker

Needs the NVIDIA Container Toolkit and the decider checkpoint in
`models/` (see below: its `source/` is installed into the image at build).

```bash
docker compose up -d --build          # → http://localhost:8765
docker compose logs -f
```

* Image: `python:3.12-slim` + the exact versions in `requirements.lock`
  (a freeze of the working venv; torch cu132 brings its own CUDA libs). ~6.6 GB.
* Nothing heavy or personal is baked in. Volumes:
  `./data` → `/data` (collection, game catalogue, exports and
  the compiled GPU kernels: the first decision on a fresh folder takes ~5 s),
  `./models` → read-only, `~/.cache/huggingface` → Whisper weights
  (`HF_CACHE=… docker compose up` to change it).
* Runs as your user (`UID`/`GID`, default 1000), so `./data` stays yours.
* Catalogue inside Docker: `docker compose run --rm decision-shelf python -m collection catalog`.
* Port published on `127.0.0.1` only: browsers allow the microphone on
  `localhost`; from another device you need HTTPS in front.
* `.env` is passed as environment, never copied into the image.

CLI, if you prefer typing or scripting:

```bash
.venv/bin/python -m collection parse "Pokémon Smeraldo completo, condizioni 8 su 10"
.venv/bin/python -m collection add   "Dark Souls per Xbox 360, con scatola, senza istruzioni"
.venv/bin/python -m collection add   "Dark Souls for Xbox 360, with the box, no manual" --language en
.venv/bin/python -m collection export out.csv
```

The spoken language defaults to `COLLECTION_LANGUAGE` (`it` or `en`, Italian when unset);
`--language/-l` overrides it for `parse` and `add`. See [Languages](languages.md).
