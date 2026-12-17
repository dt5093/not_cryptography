# Lotería (game 6) — design

Date: 2026-12-17. Approved in conversation ("Looks right").

## Why
A sixth game: win a round of Lotería. It has to follow the owner's rule: everything is beatable,
just hard. Luck alone can't make you lose.

## Approaches
- **Chosen: race the computer, and luck can't make you lose.** You play against three computer
  players. When one of them wins, a fresh round starts. You lose only by missing a call or
  by shouting ¡Lotería! falsely.
- Rejected: the caller reads only a riddle and you deduce the card. Owner picked the race.
- Built like every other game: the rules (`notcrypto/games/loteria.py`) are separate from the
  screen (`notcrypto/ui/games/loteria.py`), and the game is added to `GAME_IDS` as the sixth.

## Rules
- Deck: 54 traditional card names with **our own drawings**, not the classic printed art. Each
  card has a short caller-style riddle line, written by us.
- Your board (tabla): **5 rows × 4 columns** (20 different cards).
- Caller: one card every **3 seconds**, shown with its picture, name and riddle line.
- Click a called card on your board to place a bean. Clicking a card that hasn't been called
  does nothing (*my call: misclicks aren't punished*).
- Win: any line, meaning a full row of 4, a full column of 5, or the four corners. Then press
  **¡Lotería!**.
- Lose: a called card on your board is still unmarked when the next card is called, or you
  shout ¡Lotería! without a line.
- When a computer player completes a line, they shout ¡Lotería! and a fresh round starts with
  new boards and a reshuffled deck. That is not a loss.
- Pauses with the master key box like every game. This counts as a second clock-like game,
  which is fine.

## Characters (unequal on purpose)
| Player | Boards | Misses |
|---|---|---|
| Mateo, grandson dragged along | 1 | ~40% of calls; bored chatter |
| Don Chuy, shopkeeper | 2 | none while focused; gets chatting (speech bubble) and misses a few calls in a row |
| Abuela | 3 | never; shouts instantly |

Their boards are shown small on the side, with their beans. Target: you win about 1 round in 5,
and a typical game lasts about 5 minutes. Tune the miss rates with a simulation.

## Six games everywhere
Every "five games" text becomes six (start screen, win text, README, FRIENDS, docs, and the
note in newly locked files). The progress counter reads "Game n/6".

## Left to the builder
The drawings, riddle wording, chatter lines, layout, and exact miss and chat numbers within
the targets.
