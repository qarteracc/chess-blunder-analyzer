"""
analyze.py

Runs Stockfish on every move a player made, finds the blunders, sorts each
blunder into a type, and saves the results to results/<username>_blunders.csv

Usage:
    python analyze.py <chess.com username> [--games N] [--depth D]

Examples:
    python analyze.py qarterac              (all games)
    python analyze.py qarterac --games 5    (only the 5 most recent games, for a quick test)

Run fetch_games.py first so games/<username>.pgn exists.
"""

import argparse
import csv
import math
import shutil
import sys
from pathlib import Path

import chess
import chess.engine
import chess.pgn

GAMES_DIR = Path("games")
RESULTS_DIR = Path("results")

# A move counts as a blunder if it drops your chance of winning by at least
# this many percentage points. Lichess uses the same 30-point rule.
BLUNDER_DROP = 30

# Points per piece, used to tell a "hung piece" apart from a hung pawn.
PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}

# Stockfish reports a forced mate as "mate in N" instead of a number.
# We turn that into a huge score so the math below still works.
MATE_SCORE = 10000

BLUNDER_COLUMNS = [
    "date", "time_control", "color", "opponent", "result", "move_number",
    "played", "best", "win_before", "win_after", "drop", "category", "link",
]

GAME_COLUMNS = [
    "date", "time_class", "color", "my_rating", "outcome", "my_moves", "blunders", "link",
]


# ---------------------------------------------------------------- engine setup

def find_stockfish(user_path):
    """Find the Stockfish program on this computer and return its path."""
    if user_path:
        return user_path

    # 1. Is "stockfish" installed somewhere the system already knows about?
    on_path = shutil.which("stockfish")
    if on_path:
        return on_path

    # 2. Was the Windows download unzipped into this project folder or into
    #    Downloads? The zip unpacks into folders named stockfish..., so look
    #    inside any of those.
    for folder in (Path("."), Path.home() / "Downloads"):
        for exe in folder.glob("stockfish*/**/stockfish*"):
            if exe.is_file() and exe.suffix in (".exe", ""):
                return str(exe)

    sys.exit(
        "Couldn't find Stockfish.\n"
        "Download it from https://stockfishchess.org/download, then right-click\n"
        "the zip and choose 'Extract All'. Leave it in Downloads or move it into\n"
        "this project folder. Or pass its location with --engine PATH."
    )


# ---------------------------------------------------------------- evaluation

def win_chance(centipawns):
    """
    Turn an engine score into a 0-100 chance of winning.

    Engine scores are in centipawns (100 = one pawn ahead). Being 3 pawns
    up vs 4 pawns up barely matters, but 0 vs 1 matters a lot, so we squash
    the score onto an S-shaped curve. Formula from Lichess.
    """
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * centipawns)) - 1)


def evaluate(engine, board, depth):
    """
    Ask Stockfish about one position.

    Returns a dict with:
      cp    - score from White's point of view, in centipawns
      mate  - "mate in N" from White's view (negative = Black mates), or None
      best  - the best move for the side to move, or None if the game is over
    """
    # Stockfish has nothing to say about finished games, so score those ourselves.
    if board.is_checkmate():
        loser_is_white = board.turn == chess.WHITE
        return {"cp": -MATE_SCORE if loser_is_white else MATE_SCORE,
                "mate": None, "best": None}
    if board.is_game_over():
        return {"cp": 0, "mate": None, "best": None}  # stalemate or other draw

    info = engine.analyse(board, chess.engine.Limit(depth=depth))
    score = info["score"].white()
    pv = info.get("pv") or [None]
    return {"cp": score.score(mate_score=MATE_SCORE), "mate": score.mate(), "best": pv[0]}


# ---------------------------------------------------------------- blunder types

def captured_value(board, move):
    """How many points of material does this move capture? (0 if none)"""
    if move is None or not board.is_capture(move):
        return 0
    if board.is_en_passant(move):
        return PIECE_VALUES[chess.PAWN]
    return PIECE_VALUES[board.piece_at(move.to_square).piece_type]


def classify(board_before, move, before, after, my_color):
    """
    Decide what kind of blunder a move was. Checks run from most to least
    serious, and the first one that matches wins.
    """
    sign = 1 if my_color == chess.WHITE else -1
    mate_before = before["mate"] * sign if before["mate"] is not None else None
    mate_after = after["mate"] * sign if after["mate"] is not None else None

    # After my move, can the opponent force checkmate?
    if mate_after is not None and mate_after < 0:
        if mate_before is None or mate_before > 0:
            return "walked into mate"

    # Before my move, could I force checkmate, and now I can't?
    if mate_before is not None and mate_before > 0:
        if mate_after is None or mate_after < 0:
            return "missed mate"

    # Is the opponent's best reply taking one of my pieces (knight or better)?
    board_after = board_before.copy()
    board_after.push(move)
    if captured_value(board_after, after["best"]) >= 3:
        return "hung a piece"

    # Was the best move capturing one of their pieces, and I didn't play it?
    if move != before["best"] and captured_value(board_before, before["best"]) >= 3:
        return "missed a capture"

    # Anything else: a weak square, a missed tactic, a bad trade...
    return "other"


# ---------------------------------------------------------------- per game

def analyze_game(engine, game, username, depth):
    """Return (list of blunder rows, number of moves I made) for one game."""
    headers = game.headers
    if headers.get("White", "").lower() == username:
        my_color = chess.WHITE
        opponent = headers.get("Black", "?")
    else:
        my_color = chess.BLACK
        opponent = headers.get("White", "?")

    # Evaluate every position in the game once. Position i is the board
    # before move i, so evals[i + 1] is the board right after move i.
    board = game.board()
    moves = list(game.mainline_moves())
    evals = [evaluate(engine, board, depth)]
    for move in moves:
        board.push(move)
        evals.append(evaluate(engine, board, depth))

    blunders = []
    my_move_count = 0
    board = game.board()
    for i, move in enumerate(moves):
        if board.turn == my_color:
            my_move_count += 1
            before, after = evals[i], evals[i + 1]

            # Flip scores so they're from my side of the board.
            sign = 1 if my_color == chess.WHITE else -1
            win_before = win_chance(before["cp"] * sign)
            win_after = win_chance(after["cp"] * sign)
            drop = win_before - win_after

            # Playing the engine's top choice is never a blunder, even if the
            # second search (one move deeper into the game) scores it lower.
            if drop >= BLUNDER_DROP and move != before["best"]:
                blunders.append({
                    "date": game_date(headers),
                    "time_control": headers.get("TimeControl", "?"),
                    "color": "white" if my_color == chess.WHITE else "black",
                    "opponent": opponent,
                    "result": headers.get("Result", "?"),
                    "move_number": board.fullmove_number,
                    "played": board.san(move),
                    "best": board.san(before["best"]) if before["best"] else "",
                    "win_before": round(win_before),
                    "win_after": round(win_after),
                    "drop": round(drop),
                    "category": classify(board, move, before, after, my_color),
                    "link": headers.get("Link", ""),
                })
        board.push(move)

    return blunders, my_move_count


def load_games(username, limit):
    """Read the player's standard-chess games from the PGN file, newest last."""
    pgn_path = GAMES_DIR / f"{username}.pgn"
    if not pgn_path.exists():
        sys.exit(f"{pgn_path} not found. Run: python fetch_games.py {username}")

    games = []
    with open(pgn_path, encoding="utf-8") as f:
        while True:
            game = chess.pgn.read_game(f)
            if game is None:
                break
            players = {game.headers.get("White", "").lower(), game.headers.get("Black", "").lower()}
            is_standard = "Variant" not in game.headers  # skip Chess960 etc.
            if username in players and is_standard:
                games.append(game)

    if limit:
        games = games[-limit:]
    return games


def game_date(headers):
    """Game date as YYYY-MM-DD."""
    return headers.get("UTCDate", headers.get("Date", "?")).replace(".", "-")


def time_class(time_control):
    """
    Turn a PGN TimeControl like "600" or "180+2" into chess.com's category.
    chess.com estimates game length as base time + 40 moves of increment.
    """
    if "/" in time_control:  # daily games look like "1/86400"
        return "daily"
    try:
        base, _, increment = time_control.partition("+")
        seconds = int(base) + 40 * int(increment or 0)
    except ValueError:
        return "unknown"
    if seconds < 180:
        return "bullet"
    if seconds < 600:
        return "blitz"
    return "rapid"


def game_summary(game, username, my_moves, blunder_count):
    """One row describing a whole game, used for the over-time report."""
    headers = game.headers
    i_am_white = headers.get("White", "").lower() == username
    result = headers.get("Result", "*")

    if result == "1/2-1/2":
        outcome = "draw"
    elif result == ("1-0" if i_am_white else "0-1"):
        outcome = "win"
    elif result in ("1-0", "0-1"):
        outcome = "loss"
    else:
        outcome = "unfinished"

    return {
        "date": game_date(headers),
        "time_class": time_class(headers.get("TimeControl", "")),
        "color": "white" if i_am_white else "black",
        "my_rating": headers.get("WhiteElo" if i_am_white else "BlackElo", ""),
        "outcome": outcome,
        "my_moves": my_moves,
        "blunders": blunder_count,
        "link": headers.get("Link", ""),
    }


def write_csv(path, columns, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


# ---------------------------------------------------------------- output

def print_summary(blunders, game_count, move_count):
    print(f"\nAnalyzed {game_count} games ({move_count} of your moves)")
    if not blunders:
        print("No blunders found. Nice.")
        return
    print(f"Blunders: {len(blunders)} ({len(blunders) / game_count:.1f} per game)\n")

    counts = {}
    for b in blunders:
        counts[b["category"]] = counts.get(b["category"], 0) + 1

    print(f"{'Blunder type':<18} {'Count':>5}  Share")
    for category, count in sorted(counts.items(), key=lambda item: -item[1]):
        share = count / len(blunders)
        bar = "#" * round(share * 30)
        print(f"{category:<18} {count:>5}  {share:>4.0%}  {bar}")

    print("\nYour 5 costliest blunders:")
    worst = sorted(blunders, key=lambda b: -b["drop"])[:5]
    for b in worst:
        print(f"  {b['date']}  move {b['move_number']:>2}: played {b['played']}, "
              f"best was {b['best'] or '?'}  "
              f"(win chance {b['win_before']}% -> {b['win_after']}%)  {b['category']}")
        print(f"      {b['link']}")


def main():
    parser = argparse.ArgumentParser(description="Find blunders in a player's chess.com games.")
    parser.add_argument("username", help="chess.com username")
    parser.add_argument("--games", type=int, default=0, help="only analyze the N most recent games")
    parser.add_argument("--depth", type=int, default=12,
                        help="how hard Stockfish thinks (default 12; higher is slower but more accurate)")
    parser.add_argument("--engine", help="path to the Stockfish program, if it isn't found automatically")
    args = parser.parse_args()

    username = args.username.lower()
    games = load_games(username, args.games)
    if not games:
        sys.exit(f"No standard games for {username} in {GAMES_DIR / (username + '.pgn')}")

    engine_path = find_stockfish(args.engine)
    print(f"Using Stockfish at {engine_path}")
    try:
        engine = chess.engine.SimpleEngine.popen_uci(engine_path)
    except (OSError, chess.engine.EngineError) as error:
        sys.exit(f"Couldn't start Stockfish at {engine_path}: {error}")

    all_blunders = []
    game_rows = []
    move_count = 0
    games_done = 0
    try:
        for game in games:
            blunders, my_moves = analyze_game(engine, game, username, args.depth)
            all_blunders.extend(blunders)
            game_rows.append(game_summary(game, username, my_moves, len(blunders)))
            move_count += my_moves
            games_done += 1
            print(f"Game {games_done}/{len(games)}: {len(blunders)} blunders")
    except KeyboardInterrupt:
        # Ctrl+C stops the run but keeps every game that already finished.
        print("\nStopped early. Saving what was analyzed so far.")
    finally:
        engine.quit()

    RESULTS_DIR.mkdir(exist_ok=True)
    blunders_path = RESULTS_DIR / f"{username}_blunders.csv"
    games_path = RESULTS_DIR / f"{username}_games.csv"
    write_csv(blunders_path, BLUNDER_COLUMNS, all_blunders)
    write_csv(games_path, GAME_COLUMNS, game_rows)

    print_summary(all_blunders, games_done, move_count)
    print(f"\nEvery blunder saved to {blunders_path}")
    print(f"One row per game saved to {games_path}")
    print(f"Next: python report.py {username}")


if __name__ == "__main__":
    main()
