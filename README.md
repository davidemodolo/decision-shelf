<div align="center">

# decision-shelf

**Catalogue your physical video games by talking to them.**

Say what you see on the shelf, in Italian or English. The draft fills itself while
you speak, and each game is saved when you move on to the next.

Everything runs on your own GPU: no cloud, no API keys, nothing leaves the house.

[Documentation](https://davidemodolo.github.io/decision-shelf/) ·
[Quick start](#quick-start) ·
[How it works](#how-it-works)

</div>

![The web app: a live draft understood from one spoken sentence, the session and the library](docs/assets/screenshot.png)

<sub>Screenshot with dummy data.</sub>

## What it does

> *"Ho trovato il professor Layton, il paese dei misteri, in italiano, completo"*

<img src="docs/assets/draft.png" alt="The draft built from that sentence" width="560" align="right">

* **Title**, copied from your words, subtitle included
* **Catalogue match**: *Professor Layton and the Curious Village*, Nintendo DS
* **Language**: Italian
* **Box and manual**: yes, because "completo" means both
* **Condition**: not said yet, so it stays unknown and the UI says so

Then keep talking:

* *"anzi, per 3DS"*: corrects the platform
* *"Poi c'è Spyro per PlayStation"*: saves Layton, starts Spyro
* *"ce l'ho anche per PS4"*: another copy, same title
* *"salva"*, *"scarta"*, *"annulla l'ultimo"*, *"riapri l'ultimo"*: commands, in any wording

<br clear="right">

## How it works

The model never writes text. For each sentence, [`pplx-decider-flash`](https://huggingface.co/perplexity-ai/pplx-decider-flash-v1.3)
answers a fixed set of **bounded questions** (which platform? box: yes, no or
not said? is this about the same game?) and **locates** the title in your words.
The app just applies the answers.

```
mic ─▶ VAD ─▶ Whisper ─▶ decision model ─▶ draft ─▶ SQLite
                          ├─ fields:  title, platform, box, manual, condition…
                          ├─ intent:  same game / new game / another copy / noise
                          └─ catalogue: 8 candidates from Wikidata, it picks one or none
```

* **No word lists, no rules**: the model understands "completo", "CIB" and
  "complete in box" from a definition, not a dictionary.
* **Every field can be "not said"**: the model never invents a value. Box and
  manual are assumed present until you say otherwise (configurable).
* **About half a second** per sentence on an RTX 3090, measured on a labelled
  set of sentences (`python -m collection eval`).
* **What you type wins**: values you edit in the UI are never overwritten.

## Quick start

Needs an NVIDIA GPU (~13 GB of VRAM for Whisper and the model).

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt

.venv/bin/python -m collection download-model        # pinned revision, ~9 GB
uv pip install --python .venv/bin/python --no-deps ./models/pplx-decider-flash-v1.3/source

.venv/bin/python -m collection catalog               # once, ~30 min: every console game on Wikidata
.venv/bin/python -m collection serve                 # → http://127.0.0.1:8765
```

Docker, the CLI and the configuration are in the [documentation](https://davidemodolo.github.io/decision-shelf/)
(sources in [`docs/`](docs/)):

* [Architecture](docs/architecture.md) · [Hands-free session](docs/hands-free.md) · [Languages](docs/languages.md)
* [Running it](docs/running.md) · [Decision model](docs/decision-model.md) · [Schema](docs/schema.md) · [Development](docs/development.md)

> **Status**: video games on ~80 platforms. Trading cards have database columns
> but are not understood yet.

## Privacy

Your collection never leaves the machine and is not versioned (`data/`, `*.csv`,
`.env` and `models/` are ignored). The only network calls are the ones you start:
the Wikidata catalogue and the model download from Hugging Face.
