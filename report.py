"""
report.py

Reads the CSV files that analyze.py made and shows how a player's blunders
and rating changed over time. Prints a table and saves two charts, each in
a light and a dark version, into the docs/ folder.

Usage:
    python report.py <chess.com username>

Run analyze.py first so results/<username>_games.csv exists.
"""

import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw straight to image files, no window needed
import matplotlib.pyplot as plt  # noqa: E402  (must come after matplotlib.use)

RESULTS_DIR = Path("results")
CHART_DIR = Path("docs")

# Years with fewer games than this are left out of the by-year chart,
# because one or two games can't show a trend.
MIN_GAMES_PER_YEAR = 5

# Blunder types in a fixed order, so each one always gets the same color.
CATEGORIES = ["hung a piece", "missed a capture", "walked into mate", "missed mate", "other"]

# Colors for each theme. The four category colors were checked to stay
# distinguishable for people with color blindness.
THEMES = {
    "light": {
        "surface": "#ffffff", "text": "#191919", "muted": "#666666",
        "grid": "#e7e7e7", "axis": "#c2c2c2",
        "line": "#257de0",
        "categories": ["#257de0", "#f47230", "#00b894", "#f2a600", "#b5b5b5"],
    },
    "dark": {
        "surface": "#191919", "text": "#efefef", "muted": "#9c9c9c",
        "grid": "#303030", "axis": "#474747",
        "line": "#338ced",
        "categories": ["#338ced", "#e76624", "#00a888", "#d28e05", "#5e5e5e"],
    },
}


# ---------------------------------------------------------------- loading

def read_csv(path):
    if not path.exists():
        sys.exit(f"{path} not found. Run analyze.py first.")
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- numbers

def stats_by_year(games, blunders):
    """
    For each year: how many games, and how many blunders of each type
    per game. Per game (not total) so a year with more games doesn't look
    worse just because it had more games.
    """
    years = {}
    for game in games:
        year = game["date"][:4]
        entry = years.setdefault(year, {"games": 0, "wins": 0,
                                        "counts": {c: 0 for c in CATEGORIES}})
        entry["games"] += 1
        if game["outcome"] == "win":
            entry["wins"] += 1

    for blunder in blunders:
        year = blunder["date"][:4]
        if year in years:
            years[year]["counts"][blunder["category"]] += 1

    for entry in years.values():
        entry["per_game"] = {c: entry["counts"][c] / entry["games"] for c in CATEGORIES}
        entry["total_per_game"] = sum(entry["per_game"].values())
    return dict(sorted(years.items()))


def print_table(years):
    header = f"{'Year':<6}{'Games':>6}{'Win %':>7}{'Blunders/game':>15}   " + \
             "  ".join(f"{c:>16}" for c in CATEGORIES)
    print(header)
    print("-" * len(header))
    for year, e in years.items():
        win_rate = e["wins"] / e["games"]
        per_type = "  ".join(f"{e['per_game'][c]:>16.2f}" for c in CATEGORIES)
        print(f"{year:<6}{e['games']:>6}{win_rate:>7.0%}{e['total_per_game']:>15.2f}   {per_type}")


# ---------------------------------------------------------------- charts

def style_axes(ax, theme):
    """Quiet gridlines and axes so the data stands out."""
    ax.set_facecolor(theme["surface"])
    ax.grid(axis="y", color=theme["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(theme["axis"])
    ax.tick_params(colors=theme["muted"], length=0, labelsize=9)


def add_titles(fig, theme, title, subtitle):
    fig.text(0.04, 0.95, title, color=theme["text"], fontsize=13, fontweight="bold", va="top")
    fig.text(0.04, 0.885, subtitle, color=theme["muted"], fontsize=9.5, va="top")


def rating_chart(games, theme, path):
    """Line chart of rapid rating, one point per game."""
    rapid = [g for g in games if g["time_class"] == "rapid" and g["my_rating"]]
    if len(rapid) < 2:
        return False
    rapid.sort(key=lambda g: g["date"])
    ratings = [int(g["my_rating"]) for g in rapid]
    # x is the game number, not the date: I often played many games in one
    # day and then nothing for months, which squashes a date axis.
    x = list(range(1, len(rapid) + 1))

    fig, ax = plt.subplots(figsize=(8, 4), facecolor=theme["surface"])
    fig.subplots_adjust(left=0.08, right=0.96, top=0.74, bottom=0.12)
    style_axes(ax, theme)
    top = max(ratings) * 1.25
    ax.set_ylim(0, top)

    # A thin divider wherever a new year starts. Years with only a game or
    # two get no label, because it would crash into the next year's label.
    years = [g["date"][:4] for g in rapid]
    for i, year in enumerate(years):
        if i == 0 or year != years[i - 1]:
            if i > 0:
                ax.axvline(x[i] - 0.5, color=theme["axis"], linewidth=0.8)
            if years.count(year) >= 3:
                ax.text(x[i], top * 0.97, year, color=theme["muted"], fontsize=9, va="top")

    ax.plot(x, ratings, color=theme["line"], linewidth=2, solid_joinstyle="round")

    # Label only the peak and the latest game, not every point.
    peak = ratings.index(max(ratings))
    ax.annotate(f"peak {ratings[peak]}", (x[peak], ratings[peak]), textcoords="offset points",
                xytext=(8, 4), color=theme["text"], fontsize=9)
    ax.annotate(f"now {ratings[-1]}", (x[-1], ratings[-1]), textcoords="offset points",
                xytext=(0, -16), ha="right", color=theme["text"], fontsize=9)

    ax.set_xlim(0, len(x) + 1)
    ax.set_xlabel("Game number", color=theme["muted"], fontsize=9)
    add_titles(fig, theme, "Rapid rating over time",
               f"My rating after each of {len(rapid)} rapid games on chess.com.")
    fig.savefig(path, dpi=200, facecolor=theme["surface"])
    plt.close(fig)
    return True


def blunder_chart(years, theme, path):
    """Stacked bars: blunders per game each year, split by blunder type."""
    shown = {y: e for y, e in years.items() if e["games"] >= MIN_GAMES_PER_YEAR}
    if not shown:
        return False
    labels = [f"{y}\n{e['games']} games" for y, e in shown.items()]
    x = range(len(shown))

    fig, ax = plt.subplots(figsize=(8, 4.4), facecolor=theme["surface"])
    fig.subplots_adjust(left=0.08, right=0.96, top=0.70, bottom=0.16)
    style_axes(ax, theme)

    bottoms = [0.0] * len(shown)
    for category, color in zip(CATEGORIES, theme["categories"]):
        heights = [e["per_game"][category] for e in shown.values()]
        # The surface-colored edge leaves a thin gap between stacked pieces.
        ax.bar(x, heights, bottom=bottoms, width=0.5, color=color, label=category,
               edgecolor=theme["surface"], linewidth=1.5)
        bottoms = [b + h for b, h in zip(bottoms, heights)]

    for i, total in enumerate(bottoms):
        ax.text(i, total + 0.04, f"{total:.1f}", ha="center", va="bottom",
                color=theme["text"], fontsize=10, fontweight="bold")

    ax.set_xticks(list(x), labels)
    ax.set_ylim(0, max(bottoms) * 1.2)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.02), ncol=5, frameon=False,
              fontsize=8.5, labelcolor=theme["muted"], handlelength=1, handleheight=1,
              columnspacing=1.2)

    skipped = [y for y in years if y not in shown]
    note = f" Left out: {', '.join(skipped)} (under {MIN_GAMES_PER_YEAR} games)." if skipped else ""
    add_titles(fig, theme, "Blunders per game, by year",
               "A blunder drops my win chance by 30+ points." + note)
    fig.savefig(path, dpi=200, facecolor=theme["surface"])
    plt.close(fig)
    return True


# ---------------------------------------------------------------- main

def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python report.py <chess.com username>")
    username = sys.argv[1].lower()

    games = read_csv(RESULTS_DIR / f"{username}_games.csv")
    blunders = read_csv(RESULTS_DIR / f"{username}_blunders.csv")
    if not games:
        sys.exit("No games in the results file. Run analyze.py again.")

    years = stats_by_year(games, blunders)
    print_table(years)

    CHART_DIR.mkdir(exist_ok=True)
    saved = []
    for name, theme in THEMES.items():
        rating_path = CHART_DIR / f"rating-{name}.png"
        blunder_path = CHART_DIR / f"blunders-{name}.png"
        if rating_chart(games, theme, rating_path):
            saved.append(rating_path)
        if blunder_chart(years, theme, blunder_path):
            saved.append(blunder_path)

    print("\nCharts saved:")
    for path in saved:
        print(f"  {path}")


if __name__ == "__main__":
    main()
