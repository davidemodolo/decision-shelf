# Hands-free session

There is one running draft per connection (`collection/conversation.py`). For
each sentence the decision model answers two intent questions, and the draft
follows:

| the sentence is about… | what happens |
|---|---|
| the game being described ("completo", "anzi, per PS3") | its values are applied; a later value replaces an earlier one |
| another game ("Poi c'è Spyro") | the draft is saved, a new one starts |
| another copy of the same game ("ce l'ho anche per PS4") | the draft is saved, a new one starts with the same title |
| no game (noise, chatter, a command alone) | nothing changes |

| command | what happens |
|---|---|
| save / next | the draft is saved |
| discard | the draft is dropped |
| undo | the last saved item is deleted |
| reopen | the last saved item is opened again as the draft |

A command can follow a description in the same breath ("Tekken 3 per
PlayStation, salva"): the description is applied first. Commands are understood
by meaning, in any phrasing and in the spoken language, not from a list.

Stopping the mic or closing the page saves the draft. A draft without a title is
not saved. Every save shows a toast with "Undo", and any saved item can be
reopened from the lists.

While you speak, partial transcripts produce a *preview* (dashed card, "New item
detected" banner): it never changes state, saves or runs a command.
