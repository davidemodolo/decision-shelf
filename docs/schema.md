# Schema

`items` (SQLite), `kind = game | card`:

| game | card |
|---|---|
| brand, title, canonical_title | title |
| console, language | language |
| has_game, has_box, has_manual, has_extras, sealed | set_name, card_number |
| edition, condition_score, notes | variant, grade |
| quantity, transcript, confidence, needs_review | … |

The card columns are in the schema already; nothing fills them yet.

`canonical_title` is the English catalogue name (`Pokemon Emerald Version`);
the title keeps the words you actually said (`Pokémon Smeraldo`, `professor Layton, il paese dei misteri`).
