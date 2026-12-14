# decision-shelf

**Lots of physical video games? Magic, Pokémon or Yu-Gi-Oh! cards? Just say what you see on the shelf or in the album, and your collection fills itself.**

Speak in Italian or English about one item after another; the draft builds
itself while you talk, and each item is saved automatically when you move on
to the next. The spoken language is a configurable [language pack](docs/languages.md).

> **Status:** video games work today (about 80 platforms). Trading cards
> (Magic, Pokémon, Yu-Gi-Oh!) are the next thing we are working on.

```
"Ho una copia di Dark Souls 1 per Xbox 360 con scatola ma mancano le istruzioni"
        ↓  ~300 ms after you stop talking
{ kind: game, title: "Dark Souls 1", console: X360,
  has_box: true, has_manual: false }
```

```
"I have Dark Souls for Xbox 360 with the box but the manual is missing"
        ↓  same result with COLLECTION_LANGUAGE=en
```

Everything runs on this machine (RTX 3090): no cloud, no API keys, no data
leaving the house.

> The name: the model never writes text, it **decides** between bounded
> options and returns a probability for each. The rest of the app is built
> around that. The Python package is still called `collection`.

## Quick start

Everything personal or generated lives in `data/` (`COLLECTION_DATA` to move it).

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt

# once: every console game from Wikidata -> data/catalog.db (~30 min)
.venv/bin/python -m collection catalog

# web app (mic + live drafts + library) -> http://127.0.0.1:8765
.venv/bin/python -m collection serve
```

Docker, the decision model setup, CLI usage and the rest are in the docs.

## Documentation

Full documentation: <https://davidemodolo.github.io/decision-shelf/> (sources in [`docs/`](docs/)).

* [Architecture](docs/architecture.md): the typed decision router, latency budget, stack
* [Hands-free session](docs/hands-free.md): what happens when you say what
* [Languages](docs/languages.md): language packs (`it`, `en`), `COLLECTION_LANGUAGE`, how to add one
* [Running it](docs/running.md): local install, Docker, CLI
* [Decision model](docs/decision-model.md): setup, env switches, design notes
* [Schema](docs/schema.md)
* [Development](docs/development.md): tests, caveats, privacy

Preview the docs locally:

```bash
uv run --no-project --with-requirements docs/requirements.txt mkdocs serve
```

## Privacy

Your collection never leaves the machine and is not versioned (`data/`, `*.csv`, `.env`, `models/` are ignored). The only network calls are the ones you start yourself: the Wikidata catalogue download and the one-time model download from Hugging Face.
