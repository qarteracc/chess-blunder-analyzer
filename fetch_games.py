"""
fetch_games.py

Downloads every game a player has on chess.com and saves them all
into one PGN file: games/<username>.pgn

Usage:
    python fetch_games.py <chess.com username>

Example:
    python fetch_games.py qarterac
"""

import sys
from pathlib import Path

import requests

# chess.com's public API. No login or API key needed.
ARCHIVES_URL = "https://api.chess.com/pub/player/{username}/games/archives"

# chess.com asks programs to identify themselves. Without this header
# some requests get blocked.
HEADERS = {"User-Agent": "chess-blunder-analyzer (student project)"}

OUTPUT_DIR = Path("games")


def get_archive_urls(username):
    """Return a list of URLs, one per month the player has games in."""
    url = ARCHIVES_URL.format(username=username.lower())
    response = requests.get(url, headers=HEADERS, timeout=15)

    if response.status_code == 404:
        sys.exit(f"chess.com has no player named '{username}'.")
    response.raise_for_status()  # stops the program on any other error

    return response.json()["archives"]


def download_month(archive_url):
    """Download one month of games as PGN text."""
    # Adding /pgn to an archive URL gives the games in PGN format
    # instead of JSON.
    response = requests.get(archive_url + "/pgn", headers=HEADERS, timeout=30)
    response.raise_for_status()
    return response.text


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python fetch_games.py <chess.com username>")
    username = sys.argv[1]

    archive_urls = get_archive_urls(username)
    if not archive_urls:
        sys.exit(f"'{username}' has no games on chess.com yet.")

    all_pgn = []
    for url in archive_urls:
        month = url.split("/games/")[1]  # e.g. "2026/11"
        pgn = download_month(url)
        game_count = pgn.count("[Event ")  # every game starts with an [Event tag
        print(f"{month}: {game_count} games")
        all_pgn.append(pgn.strip())

    OUTPUT_DIR.mkdir(exist_ok=True)
    output_file = OUTPUT_DIR / f"{username.lower()}.pgn"
    # A blank line between months keeps the games separate in the file.
    output_file.write_text("\n\n".join(all_pgn) + "\n", encoding="utf-8")

    total = sum(pgn.count("[Event ") for pgn in all_pgn)
    print(f"\nSaved {total} games to {output_file}")


if __name__ == "__main__":
    main()
