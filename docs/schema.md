# Schema

`items` (SQLite) has one column per field of `Item` (`collection/item.py`), which
is the only place the fields are defined: their types give the column types,
the defaults and how values from the UI are read.

| fields | |
|---|---|
| title, canonical_title | what you said, and the English catalogue name |
| console, language | platform and region codes (`collection/lexicon.py`) |
| has_game, has_box, has_manual, has_extras, sealed | what the copy includes |
| edition, condition_score, notes, quantity | |
| transcript | the sentences that built the item |

Derived columns, for listing and filtering: `confidence` (lowest field
confidence) and `needs_review`. `decisions` (JSON) keeps the confidence and the
source (`assumed`, `catalog`, `voice`, `user`) of every field, so a reopened item
behaves exactly as before saving.

`canonical_title` is the English catalogue name (`Pokemon Emerald Version`);
the title keeps the words you actually said (`Pokémon Smeraldo`, `professor Layton, il paese dei misteri`).

## Upgrading

A database from an earlier version is upgraded on the first connection: new
columns are added, obsolete ones (the trading-card columns) dropped, and items
saved without `decisions` get one in which every saved value counts as spoken.
To add a field, add it to `Item` and, if the model should fill it, a question
in `understand.py`.
