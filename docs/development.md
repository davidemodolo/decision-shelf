# Development

## Tests

```bash
./test.sh                         # throwaway Docker container: no GPU, models or venv needed
./test.sh -k "commands or noise"  # arguments go to pytest
```

The container runs as you with the repository mounted read-only, so it leaves
no files behind. It installs only `pytest`, `httpx2`, `rapidfuzz`, `numpy` and
`fastapi`, at the versions in `requirements.lock`.

Tests never load the model: `tests/fake_model.py` is a scripted stand-in that
answers each sentence as the test says. They check what the app does with the
answers (drafts, saves, commands, sources, catalogue). Whether the model answers
well is measured separately, on the GPU, with `python -m collection eval`
(see [Decision model](decision-model.md)).

## Changing a question

1. Add the sentence that goes wrong to `tests/eval/sentences.jsonl`, with what
   it should give, and run `eval` to see it fail.
2. Change the wording of the question or of its options in
   `collection/understand.py`: describe meanings and definitions, never lists
   of words.
3. Run `eval` again: the sentence passes and no other check gets worse.

## Privacy and what is not in the repo

Your collection never leaves the machine and is not versioned: `data/`
(database, game catalogue, exports), any `*.csv`, `.env` and `models/` are in
`.gitignore` and `.dockerignore`. The only network calls are the ones you start
yourself: the Wikidata catalogue download and the model download from Hugging
Face.
