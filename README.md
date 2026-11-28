# Chess Blunder Analyzer

A Python tool that downloads my chess.com games, runs every move through the
[Stockfish](https://stockfishchess.org/) chess engine, and finds which kinds of
blunders cost me the most games.

**Status:** in progress. Downloading games, finding blunders, and sorting them
by type all work. A report on how my blunders change over time is next.

## Roadmap

- [x] Download every game for a chess.com player as PGN
- [x] Run Stockfish on each of my moves and flag big drops in win chance (blunders)
- [x] Sort each blunder into a type:
  - walked into a checkmate
  - missed a checkmate
  - hung a piece
  - missed a free capture
- [ ] Report how each blunder type changes over time

## Setup (Windows)

1. Install Python 3.11 or newer from [python.org](https://www.python.org/downloads/).
   On the installer's first screen, check **Add python.exe to PATH**.
2. Download this project and open PowerShell in its folder.
3. Install the libraries it uses:

   ```
   python -m pip install -r requirements.txt
   ```

4. Download Stockfish from [stockfishchess.org/download](https://stockfishchess.org/download/),
   open the zip, and drag the `stockfish` folder inside it into this project folder.

## Usage

Download all of a player's games:

```
python fetch_games.py qarterac
```

This creates `games/qarterac.pgn` with every game from the account.

Find the blunders:

```
python analyze.py qarterac
```

This prints a summary and saves every blunder to `results/qarterac_blunders.csv`,
which opens in Excel or Google Sheets. Add `--games 5` to try it on just the 5
most recent games first.

## How it works

1. **`fetch_games.py`** asks chess.com's
   [public API](https://www.chess.com/news/view/published-data-api) for the list
   of months the player has games in, downloads each month as PGN text, and
   joins them into one file.

2. **`analyze.py`** reads the games with the
   [python-chess](https://python-chess.readthedocs.io/) library and asks
   Stockfish to score every position.

   - **Finding blunders.** Stockfish scores positions in *centipawns*
     (100 = one pawn ahead). The script turns that score into a 0–100% chance of
     winning, using the same formula as Lichess. A move is a blunder if it drops
     my win chance by **30 points or more**. Using win chance instead of raw
     centipawns means losing a pawn in an equal position counts, but dropping
     from +12 to +9 when I'm already crushing doesn't.
   - **Sorting blunders.** Each blunder is checked against these rules in order,
     and the first match is its type:

     | Type | Rule |
     |---|---|
     | walked into mate | After my move, the opponent has a forced checkmate |
     | missed mate | Before my move, I had a forced checkmate, and now I don't |
     | hung a piece | The opponent's best reply captures my knight, bishop, rook or queen |
     | missed a capture | The best move was capturing their knight or better, and I didn't |
     | other | Anything else: a missed tactic, a weak square, a bad trade |

## Limitations

- Stockfish searches 12 moves deep by default so all games finish in a few
  minutes. Deeper searches (`--depth 18`) are more accurate but much slower.
- The blunder types are simple rules, not real chess understanding. A
  "hung a piece" might really be a missed tactic that loses a piece two moves later.
