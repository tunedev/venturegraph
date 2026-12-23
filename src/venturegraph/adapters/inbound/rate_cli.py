from collections.abc import Callable
from pathlib import Path

from venturegraph.adapters.inbound import evidence_csv

Rate = Callable[[dict], dict[str, str]]
Say = Callable[[str], None]


def rate_csv(
    path: Path, rate: Rate, columns: list[str], say: Say = print, again: bool = False
) -> None:
    """Fills one rater's columns on each row it has not rated, or every row with `again`,
    saving after each."""
    _, rows = evidence_csv.load(path, columns)
    pending = [i for i, row in enumerate(rows) if again or not row.get(columns[0])]
    say(f"{len(pending)} rows to rate.")
    for n, i in enumerate(pending, 1):
        rows = evidence_csv.update(path, {i: rate(rows[i])}, columns)
        say(f"  {n}/{len(pending)}  {rows[i]['vendor']} -> {rows[i]['customer']}")
