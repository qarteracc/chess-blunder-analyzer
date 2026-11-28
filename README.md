# Chess Blunder Analyzer

A Python tool that downloads my chess.com games, runs every move through the
[Stockfish](https://stockfishchess.org/) chess engine, and finds which kinds of
blunders cost me the most games.

## Why I built this

My parents gave me a chess board and taught me how the pieces move, and my 2
brothers and I played against each other and not for once turned the tv on that
week. I then downloaded the chess app and my rating got taken down from 838 to 200
when I first played online. It was a bad feeling. Many of those were when I was
slacking off or when I left early, and I'm not familiar with many strategies. This
tool I created is used to discover what I'm doing incorrect and to enhance my elo.
I found that over half of the mistakes I made were simply to leave pieces where they
could be taken for free.

## Results from my games

93 games, 2,120 of my moves, 144 blunders.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/blunders-dark.png">
  <img alt="Stacked bar chart of blunders per game by year: about 1.7 in 2023, 1.4 in 2025, 1.5 in 2026. Hanging a piece is the largest part every year, about 0.8 to 0.9 per game." src="docs/blunders-light.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/rating-dark.png">
  <img alt="Line chart of rapid rating over 87 games, from a peak of 838 in 2023 down to about 135 in early 2026, now 216." src="docs/rating-light.png">
</picture>

| Year | Games | Blunders per game | Hung a piece | Missed a capture | Walked into mate | Missed mate | Other |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2023 | 27 | 1.67 | 0.85 | 0.26 | 0.11 | 0.00 | 0.44 |
| 2025 | 28 | 1.43 | 0.79 | 0.21 | 0.04 | 0.04 | 0.36 |
| 2026 | 37 | 1.54 | 0.89 | 0.24 | 0.03 | 0.11 | 0.27 |

*2024 is left out because it has only one game.*

**What the numbers show:**

- **Hanging pieces is my biggest problem, and it hasn't changed.** It's more than
  half of all my blunders, about 0.8 to 0.9 per game in every year.
- **My blunder rate stayed about the same while my rating dropped** from 838 to
  around 200. Fewer blunders overall isn't where my rating went.
- **Missed mates went up in 2026.** In one game I played `d4` when `Qxf7#` was
  checkmate in one.

## How to use it

### Setup (Windows)

1. Install Python 3.11 or newer from [python.org](https://www.python.org/downloads/).
   On the installer's first screen, check **Add python.exe to PATH**.
2. Download this project and open PowerShell in its folder.
3. Install the libraries it uses:

   ```
   python -m pip install -r requirements.txt
   ```

4. Download Stockfish, the free chess engine that does the actual move
   analysis, from [stockfishchess.org/download](https://stockfishchess.org/download/).
   Right-click the zip and choose **Extract All**. The script finds it in your
   Downloads folder or in this project folder.

### Run it

```
python fetch_games.py qarterac
python analyze.py qarterac
python report.py qarterac
```

| Step | What it makes |
|---|---|
| `fetch_games.py` | `games/qarterac.pgn`, every game from the account |
| `analyze.py` | `results/qarterac_blunders.csv` (every blunder) and `results/qarterac_games.csv` (one row per game). Both open in Excel or Google Sheets. |
| `report.py` | The by-year table above, and the charts in `docs/` |

`analyze.py` takes a couple of minutes for 100 games. Add `--games 5` to try it on
just the 5 most recent games first.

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

3. **`report.py`** groups games by year, divides blunders by games played (so a
   year with more games doesn't look worse just for having more), and draws the
   charts with [matplotlib](https://matplotlib.org/). Each chart is saved in a
   light and a dark version so it matches your GitHub theme.

## Limitations

- Stockfish searches 12 moves deep by default so all games finish in a few
  minutes. Deeper searches (`--depth 18`) are more accurate but much slower.
- The blunder types are simple rules, not real chess understanding. A
  "hung a piece" might really be a missed tactic that loses a piece two moves later.
- 93 games is a small sample. One bad week can move a year's numbers.
- Different Stockfish versions judge some positions differently. On the same
  93 games, an older version found 124 blunders instead of 144, but the main
  pattern was the same: hanging pieces was more than half of them.
