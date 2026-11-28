# Chess Blunder Analyzer

A Python tool that downloads my chess.com games, runs every move through the
[Stockfish](https://stockfishchess.org/) chess engine, and finds which kinds of
blunders cost me the most games.

**Status:** in progress. Downloading games works. Engine analysis is next.

## Roadmap

- [x] Download every game for a chess.com player as PGN
- [ ] Run Stockfish on each of my moves and flag big evaluation drops (blunders)
- [ ] Sort each blunder into a type:
  - hung a piece
  - missed a free capture
  - missed a checkmate
  - walked into a checkmate
- [ ] Report which blunder type shows up most, and how that changes over time

## Setup (Windows)

1. Install Python 3.11 or newer from [python.org](https://www.python.org/downloads/).
   On the installer's first screen, check **Add python.exe to PATH**.
2. Download this project and open PowerShell in its folder.
3. Install the libraries it uses:

   ```
   python -m pip install -r requirements.txt
   ```

## Usage

Download all of a player's games:

```
python fetch_games.py qarterac
```

This creates `games/qarterac.pgn` with every game from the account.

## How it works

1. **`fetch_games.py`** asks chess.com's
   [public API](https://www.chess.com/news/view/published-data-api) for the list
   of months the player has games in, downloads each month as PGN text, and
   joins them into one file.
