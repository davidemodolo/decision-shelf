# Languages

What you say is parsed with a **language pack**: a single object that holds
every word-based piece of the pipeline. Two packs ship today:

| code | name | notes |
|---|---|---|
| `it` | Italiano | the original behaviour, unchanged; the default |
| `en` | English | idiomatic spoken English for every rule category |

Platforms (consoles) are language-neutral and shared: "Switch", "PS4" and
"Game Boy Advance" are the same in every language. Only spoken patterns such as
"per PC" / "for PC" or "Playstation due" / "Playstation two" live in the pack.

## Choosing the language

* Default: the `COLLECTION_LANGUAGE` environment variable (`it` or `en`),
  `it` when unset. It is read on every call, so a `.env` entry or a changed
  variable applies without code changes. An unknown value fails with a clear
  `unknown language 'xx' (available: it, en)` error.
* CLI: `parse` and `add` take `--language/-l`, e.g.
  `python -m collection parse -l en "Dark Souls for Xbox 360, no manual"`.
* Web: a session fixes its language when the WebSocket is opened (below). The
  Whisper model is shared by all sessions; only the `language` argument and the
  hallucination filter differ per call.

Codes are case-insensitive and accept a region suffix (`EN`, `en-US`).

## What a pack contains

`collection/languages/base.py` defines the frozen `Language` dataclass. A pack
(`it.py`, `en.py`) fills in:

| area | fields |
|---|---|
| identity | `code`, `name`, `whisper_language`, `whisper_prompt` (proper nouns only), `hallucinations` |
| rules | `rules` (packaging, `has_game`, sealed, editions, region/language, condition words, notes), `platform_patterns` (spoken extras per console code), `region_labels`, `title_aliases` |
| numbers | `number_words`, `trailing_numbers`, `title_one_word`, `score_re` ("8 out of 10", "condition 7.5", "I'd say a 7"), `quantity_re` ("two copies") |
| segmentation | `split_re` (connectives such as "and then", "next one is"), `sentence_re`, `stopwords`, `title_leading_words`, `title_leading_word_anywhere`, `apostrophe_prefix_re`, `title_small_words`, `console_cue_re`, `language_cue_re` |
| conversation | `commands`, `trailing_command_re`, `correction_re`, `new_item_re`, `clone_re` |
| cards | `card_hint_re`, `card_number_re`, `card_grade_word_re`, `card_set_re`, `card_variants`, `card_conditions`, `card_stopwords` |
| decision model | `cues` (words that justify asking a question), `decider` (question and prompt texts), `summary` (draft summary for the "new item?" prompt) |

Regexes are compiled once when the pack is imported, and the combined, sorted
rule list (pack rules plus one console rule per platform) is cached per pack.
All patterns run on text folded by `text.fold` (lowercase, accents stripped,
curly quotes straightened).

Rules are consumed in `order` (negatives first, bare mentions last) and their
spans are masked out of the text. A rule whose `field` is not an item field
(for example `copy_phrase`, `new_item_cue`) only masks words so they never leak
into the title.

## Adding a language

1. Copy `collection/languages/en.py` to `<code>.py` and translate every field.
   Keep the folding conventions in mind: patterns see lowercase text without
   accents.
2. Register the pack in `collection/languages/__init__.py` (`_PACKS`).
3. Cover it in tests: put extraction, conversation and command cases in
   `tests/test_language_<code>.py` (see `tests/test_language_en.py`), and keep
   packs isolated (`tests/test_languages.py` checks that a command of one pack
   is not matched by another).
4. Titles must survive trimming: stopwords are removed only from the edges of
   a title, so "The Legend of Zelda" and "Breath of the Wild" stay intact. Do
   not put real title starters in `stopwords` unless `title_leading_words`
   protects them (English keeps "the", "a", "an" and "no" for "No More Heroes").
5. The decision-model texts in `decider` are not validated without the GPU and
   the checkpoint; review them by hand.

New spoken-language data always goes in the pack, never in shared code.

## Choosing the language in the web UI

The header has a language dropdown. The choice is remembered in the browser
(`localStorage`), defaults to `COLLECTION_LANGUAGE`, and applies to the next
session: changing it stops the microphone, saves the open draft (the old
connection closes) and reconnects with `?language=<code>`. The voice-command
hints and the typing example update with it.

## API contract

`GET /api/languages`

```json
{"default": "it", "languages": [
  {"code": "it", "name": "Italiano", "example_sentence": "Dark Souls per Xbox 360, con scatola, senza istruzioni",
   "voice_hints": ["salva", "prossimo", "scarta", "annulla l'ultimo", "riapri l'ultimo", "..."]},
  {"code": "en", "name": "English", "example_sentence": "...", "voice_hints": ["save", "next", "..."]}
]}
```

`default` is the pack named by `COLLECTION_LANGUAGE`. `example_sentence` and
`voice_hints` are what the web UI shows under the text box. The first five
hints are real voice commands, and a test keeps them that way.

`WS /ws?language=en` opens a session in that language. Without the query
parameter the default language is used. The first event the server sends is
`hello`, and it carries the language the session actually uses:

```json
{"type": "hello", "language": "en", "asr": "...", "decider": "...", "speaking": false, "draft": null}
```

An unknown code is rejected cleanly: the server accepts the connection, sends
`{"type": "error", "code": "unknown_language", "message": "unknown language 'xx' (available: it, en)"}`
and closes it with WebSocket close code 1008. A session cannot change language
after it is created; to switch, open a new connection (the UI does this).

Python: `Session(language="en")` and `Conversation(language="en")` take a code
or a `Language`; `extract(text, lang=...)`, `match_command(text, lang)`,
`build_questions/refine/ask_new_item(..., lang=...)` and
`Transcriber.transcribe(pcm, language=...)` take a `Language` and default to
`default_language()`.
