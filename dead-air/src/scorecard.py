"""Keeps the result of every show, so you can compare the two builds.

Run `uv run src/scorecard.py` to print the comparison.
"""

import csv
from collections import defaultdict
from pathlib import Path
from statistics import median

SHOWS = Path(__file__).parent.parent / "shows.csv"
COLUMNS = ["build", "listeners", "longest_silence", "cohost_dead_air", "reply_times"]


def save(build: str, result: dict, path: Path = SHOWS) -> None:
    is_new = not path.exists()
    with path.open("a", newline="") as file:
        writer = csv.writer(file)
        if is_new:
            writer.writerow(COLUMNS)
        writer.writerow(
            [
                build,
                result["listeners"],
                f"{result['longest_silence']:.2f}",
                f"{result['dead_air']['cohost']:.2f}",
                " ".join(f"{seconds:.3f}" for seconds in result["reply_times"]),
            ]
        )


def compare(path: Path = SHOWS) -> str:
    if not path.exists():
        return "No shows yet. Host one first."

    shows = defaultdict(list)
    with path.open(newline="") as file:
        for row in csv.DictReader(file):
            shows[row["build"]].append(row)

    lines = [
        f"{'Build':<18}{'Shows':>6}{'Replies':>9}{'Typical':>9}{'Slowest':>9}"
        f"{'Listeners':>11}"
    ]
    for build, rows in shows.items():
        replies = [float(s) for row in rows for s in row["reply_times"].split()]
        typical = f"{median(replies):.2f}s" if replies else "-"
        slowest = f"{max(replies):.2f}s" if replies else "-"
        listeners = round(median(int(row["listeners"]) for row in rows))
        lines.append(
            f"{build:<18}{len(rows):>6}{len(replies):>9}{typical:>9}{slowest:>9}"
            f"{listeners:>11}"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    print(compare())
