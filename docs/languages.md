# Languages

The decision model understands any language, so the spoken language matters to
one component only: **Whisper**, which transcribes better when it is told what
it will hear. Two languages are offered:

| code | name |
|---|---|
| `it` | Italiano (default) |
| `en` | English |

There is nothing else per language: no word lists, commands or rules. Adding a
language is one line in `collection/languages.py`, with a Whisper language code.

## Choosing the language

* Default: the `COLLECTION_LANGUAGE` environment variable, `it` when unset,
  read on every call. Codes are case-insensitive and accept a region suffix
  (`EN`, `en-US`); an unknown one fails with
  `unknown language 'xx' (available: it, en)`.
* Web: the **Language** selector in the header. The choice is kept in the
  browser and applies to the next connection: changing it stops the microphone
  and reconnects.

## Web API

The assumed packaging (see [Hands-free session](hands-free.md)) works the same
way: `GET /api/packaging` returns `{"default": "complete", "options": [...]}`,
`WS /ws?packaging=box` sets it, `hello` carries it, and an unknown value gets
`code: "unknown_packaging"`.

* `GET /api/languages` returns `{"default": "it", "languages": [{"code": "it", "name": "Italiano"}, ...]}`.
* `WS /ws?language=en` opens a session in that language; without the parameter
  the default applies. The first event, `hello`, carries the session's
  `language`. An unknown code gets an `error` event with
  `code: "unknown_language"`, then the socket closes with code 1008.
