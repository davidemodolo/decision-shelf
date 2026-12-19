# Architecture

## A decision model, not a text generator

The model never writes prose, JSON or titles. For every sentence it answers a
fixed set of **bounded questions** (pick one option, with a probability) and
**locates** the words that are the title, copied verbatim from what you said.
Application code only applies the answers. There are no word lists, regexes or
per-language rules: the model reads Italian, English and anything in between.

| Stage | What it does | Time (RTX 3090) | Where |
|---|---|---|---|
| VAD | is there speech? | ~1 ms / 32 ms frame | `vad.py` |
| ASR | faster-whisper, partials while you speak, then the final text | 70-120 ms / 6 s audio | `asr.py` |
| Fields | title and notes (Locate), platform, language, box, manual, extras, sealed, edition, condition, copies | ~450 ms | `understand.py` |
| Intent | is the sentence about the current game, another game, another copy, or none? Which command, if any? | ~65 ms | `understand.py` |
| Catalogue | fuzzy retrieval of 8 candidates, the model picks one or none | one short call | `titles.py` |
| Draft | apply the answers to the running draft, save, undo, reopen | < 1 ms | `conversation.py` |

Two choices make this reliable:

1. **Every question can say "not said".** Each choice has an explicit
   `not_said` option, so the model never has to invent a value, and its top
   answer is taken as it is. Locate has no such option, so a title span counts
   only above `SPAN_MIN`.
2. **Field questions see the sentence alone, intent questions also see the
   draft.** Asked about "salva" alone, the field questions answer anyway (the
   title is "salva", the language is Italian because the sentence is). So the
   fields of a sentence that is not about a game are dropped, whatever they say.

Every field keeps its confidence and its source (`assumed`, `catalog`, `voice`,
`you`). A weaker source never overwrites a stronger one: assumptions (box and
manual, see [Hands-free session](hands-free.md)) and the catalogue fill gaps,
what you say overwrites what you said before, what you type in the UI is final.
Sources are saved with the item, so a reopened item comes back exactly as it
was: the voice can still correct what was said, never what you typed.

## The stack

```
browser mic ──16 kHz PCM──▶ WebSocket ──▶ Session (VAD → ASR → decision model)
                                              │
                                              ▼
                                           SQLite
```

* **ASR**: `faster-whisper` `large-v3-turbo` on CUDA. The VAD runs on the audio
  thread, Whisper on its own thread. Finished segments are transcribed in order
  and never dropped; partials are a single slot that newer audio overwrites, so
  a slow GPU means fewer partials, never a backlog. Whisper gets a prompt of
  console names only, and an echo of that prompt on near-silence is dropped.
* **Segments**: a ~520 ms pause closes a segment; after 6 s of speech ~260 ms is
  enough, and 14 s is a hard cut.
* **VAD**: Silero VAD v5 (ONNX), so silence is never transcribed.
* **Decision model**: `pplx-decider-flash-v1.3` (Qwen3.5-4B with a readout head
  and a Locate adapter, Apache-2.0, ~10 GB of VRAM), pinned to one revision.
  See [Decision model](decision-model.md).
* **Partials**: the model also reads partial transcripts, to preview the draft
  while you speak. A preview never changes state, saves or runs a command, and
  the time it takes paces the next partial.
* **Catalogue**: every console game Wikidata knows, with Italian and English
  names (`python -m collection catalog`, ~30 min once). `rapidfuzz` proposes
  the 8 closest games, those on the spoken platform first, and the model picks
  one or none. The catalogue title is kept as `canonical_title` next to what you
  said, and fills the platform when you did not say it.
* **Storage**: one SQLite table whose columns are the fields of `Item`, plus
  who set each field (see [Schema](schema.md)).
