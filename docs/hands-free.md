# Hands-free session

There is one running draft per connection (`collection/conversation.py`).
Each final utterance becomes a *patch* that is merged into the draft or
starts a new item:

| you say | what happens |
|---|---|
| details without a title ("mancano le istruzioni" / "the manual is missing") | merged into the draft |
| "anzi…", "mi sono sbagliato…", "no aspetta…" / "actually…", "sorry…", "I mean…", "no wait…" | merged; the title may change |
| a different title | draft saved, new draft |
| "ce l'ho anche per PS4", "un'altra copia" / "I also have it for PS4", "another copy" | draft saved, new draft with the same title |
| a save or next command (also at the end of a sentence) | draft saved |
| a discard command | draft dropped |
| an undo / reopen command | delete / reopen the last saved item |
| stop the mic, close the page | draft saved |

## Voice commands per language

Commands are spoken-language data, so they belong to the language pack of the
session (see [Languages](languages.md)): an English command is not recognised
in an Italian session and vice versa. A command must be a short utterance
(at most six words), so "save the world for Xbox 360" is a title, not a command.

| action | `it` | `en` |
|---|---|---|
| save | `salva`, `salvalo`, `ok salvalo`, `conferma`, `registra`, `fatto`, `fine`, `basta così`, `ho finito` | `save`, `save it`, `ok save it`, `confirm`, `register it`, `done`, `that's it`, `that's all`, `I'm done` |
| next item | `prossimo`, `successivo`, `avanti`, `passiamo al prossimo`, `altro gioco` | `next`, `next one`, `next game`, `another one`, `go to the next one`, `move on to the next` |
| discard the draft | `scarta`, `butta via`, `lascia stare`, `ricomincia`, `annulla`, `cancella` | `discard`, `scrap it`, `scratch that`, `forget it`, `never mind`, `start over`, `delete this` |
| undo the last saved | `annulla l'ultimo`, `cancella l'ultimo`, `togli il precedente` | `undo`, `undo last`, `undo the last one`, `delete the last one` |
| reopen the last saved | `riapri l'ultimo`, `modifica l'ultimo`, `torna al precedente` | `reopen last`, `reopen the last one`, `edit the last one`, `go back to the last one` |

At the end of a longer sentence only a save or next command is recognised:
`…, salva` / `…, prossimo` (`it`) and `…, save` / `…, next` (`en`).

Ambiguous titles ("Mario Galaxy" after "Super Mario Galaxy") are sent to the
decision model as one yes/no question; without the model a conservative rule
decides. Partial transcripts produce a rules-only *preview* (dashed card,
"New item detected" banner) that never changes state. Every auto-save
shows a toast with "Undo"; any saved item can be reopened from the lists.
