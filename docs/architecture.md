# Architecture

## Why it feels instant

The coffee-shop demo is not "a faster LLM". It is a **typed decision router**:
the model never writes prose or JSON, it answers bounded questions and returns
labels **with probabilities**. Application code then applies the answer or asks
you. That splits the latency budget into things you can actually attack:

| Stage | What it does | Budget | Where |
|---|---|---|---|
| VAD | is there speech? | ~1 ms / 32 ms frame | `vad.py` |
| ASR partial | re-decode the growing segment | 70–120 ms / 6 s audio | `asr.py` |
| Rules | 90 % of the fields are closed vocabulary (consoles, "senza manuale" / "no manual", "8 su 10" / "8 out of 10") | < 1 ms | `languages/`, `lexicon.py`, `extract.py` |
| Same item or new? | merge into the running draft, or save it and start a new one | < 1 ms (rules) | `conversation.py` |
| Decision model | only the *ambiguous* fields / boundaries, one joint pass | 40–90 ms | `decider.py` |
| UI | mutate state, no re-render round-trip | ~5 ms | `static/index.html` |

Two deliberate choices make this work:

1. **Rules first, model second.** A regex wins against a 4B model on
   `"senza istruzioni"` / `"no instructions"`: it is exact, free and 1000× faster. The decision
   model is only called for fields that are still uncertain after the rules
   (`build_questions()` returns an empty dict when nothing is ambiguous, so the
   model is *not called at all*).
2. **Confidence is a first-class output.** Every field carries `0..1` and a
   source (voice / catalog / model / you). The UI paints green / amber / red
   and marks fields never mentioned as "Not said yet".

## The stack

```
browser mic ──16 kHz PCM──▶ WebSocket ──▶ Session (VAD → ASR → rules → decider)
                                              │
                                              ▼
                                        SQLite
```

* **ASR** – `faster-whisper` `large-v3-turbo` on CUDA (~90 ms for a 6 s clip).
  The VAD runs on the audio thread; Whisper runs on its own thread. Finished
  segments are transcribed in order and never dropped; partials are a single
  slot that newer audio overwrites, so a slow GPU means fewer partials, never
  a growing backlog. Whisper gets a prompt with proper nouns only (console
  names): packaging words or the current title in the prompt get echoed back
  on noise. The usual silence hallucinations of the session's language are dropped.
* **Segments** – a ~520 ms pause closes a segment; after 6 s of speech a
  ~260 ms pause is enough, and 14 s is a hard cut (the next segment starts
  immediately). One transcript is split at sentence ends and spoken
  connectives ("poi ho", "il prossimo è") before classification, so details
  said in one breath still land on the right game.
* **VAD** – Silero VAD v5 (ONNX) for start/end of speech, so silence is never
  transcribed (this is what prevents Whisper hallucinating on pause).
* **Decision model** – `pplx-decider-flash-v1.3`
  (`perplexity-ai/pplx-decider-flash-v1.3`, Qwen3.5-4B + a 255-row readout head,
  Apache-2.0, ~9 GiB BF16 → fits comfortably in 24 GB). Questions are
  `choice` / `noul` (yes/no) / `score`, and it answers all of them in one
  non-causal pass.
* **Languages** – everything word-based lives in a *language pack*
  (`collection/languages/`: `it`, `en`): packaging/condition/edition rules,
  stopwords, number words, voice commands, card cues, title aliases, Whisper
  language and hallucinations, and the decision-model question texts. A session
  fixes its pack at creation; the Whisper model is shared and only receives a
  different `language` per call. The shared code (title trimming, fuzzy
  catalogue matching, confidence logic, storage) just reads data from the
  pack. See [Languages](languages.md).
* **Platforms** – ~80 consoles and computers (Nintendo, PlayStation, Xbox,
  Sega, Atari, NEC/SNK, 3DO, CD-i, C64, Amiga, MSX…) in `lexicon.PLATFORMS`,
  each with its spoken patterns.
* **Title resolution** – the voice-ordering demo worked because its menu was a
  closed list. Titles are open vocabulary, so the app closes it with a local
  catalogue of every console game Wikidata knows (CC0, ~70 consoles, Italian
  and English names and aliases; `python -m collection catalog`, no API key,
  ~30 min once). Then:
  1. fuzzy retrieval (`rapidfuzz`, ~10 ms) over that catalogue + a curated alias table, scored so that
     missing words, a different number (roman numerals = digits) or another
     console count against a match: "Metroid" is not "Metroid Dread";
  2. the English catalogue title is kept next to what you said (`canonical_title`);
     your words stay the title;
  3. the console comes from the catalogue only if the game exists on one
     console; otherwise the decision model *chooses* among the consoles the
     game came out on (a closed `choice`, as in the demo), shown amber.
  Without the catalogue everything works as before, with fewer matches.
* **Storage** – one SQLite table with a `kind` discriminator, which is what lets
  games and cards share the same voice pipeline.
