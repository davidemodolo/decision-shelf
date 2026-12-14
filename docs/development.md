# Development

## Tests

```bash
.venv/bin/python -m pytest -q     # local venv
./test.sh                         # throwaway Docker container, no GPU, models or venv needed
```

The tests never need a GPU or the models, so `./test.sh` only installs `pytest`, `rapidfuzz`, `numpy`, `fastapi` and `httpx` (the last two for the web contract tests, which are skipped when they are missing).

## Notes and caveats


* Partial transcripts are noisy by nature: truncated speech produces garbage
  for a moment before the full segment arrives. That is why partials only
  drive the preview and never save or split anything.
* Titles are cut from the leftover words between rule matches and trimmed of
  filler words *at the edges only*, so "Esploratori del Cielo" and "Il Signore
  degli Anelli" survive. A leftover word no rule knows ("graffiato") can still
  look like a title; lowercase single words are treated as details, not new
  games. If you hit one, add it to the `stopwords` of that language pack
  (`collection/languages/`).
* The model is *not* a security boundary: the fields it fills are still just
  data, and disabling auto-apply is a UI decision (`MIN_ACCEPT` in
  `decider.py`).

## Privacy and what is not in the repo

Your collection never leaves the machine and is not versioned: `data/`
(database, game catalogue, exports), any `*.csv`, `.env` and `models/` are in
`.gitignore` and `.dockerignore`. The only network calls are the ones you start
yourself: the Wikidata catalogue download and the one-time model download from
Hugging Face.
