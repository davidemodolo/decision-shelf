# decision-shelf

**Lots of physical video games? Magic, Pokémon or Yu-Gi-Oh! cards? Just say what you see on the shelf or in the album, and your collection fills itself.**

Speak in Italian or English about one item after another; the draft builds
itself while you talk, and each item is saved automatically when you move on
to the next. The spoken language is a configurable [language pack](languages.md).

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
