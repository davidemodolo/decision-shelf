# decision-shelf

**Catalogue your physical video games by talking to them.**

Say what you see on the shelf, in Italian or English. The draft fills itself
while you speak, and each game is saved when you move on to the next.
Everything runs on your own GPU: no cloud, no API keys, nothing leaves the house.

![The web app: a live draft understood from one spoken sentence, the session and the library](assets/screenshot.png)

*Screenshot with dummy data.*

> *"Ho trovato il professor Layton, il paese dei misteri, in italiano, completo"*

becomes title *professor Layton, il paese dei misteri* (catalogue: *Professor
Layton and the Curious Village*, Nintendo DS), Italian, box and manual. The
condition was not said, so it stays unknown.

The model never writes text: it answers bounded questions with probabilities and
locates the title in your words. Start with [Architecture](architecture.md),
then [Running it](running.md).

> **Status**: video games on ~80 platforms. Trading cards have database columns
> but are not understood yet.
