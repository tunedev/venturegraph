from collections.abc import Callable
from pathlib import Path

from venturegraph.adapters.inbound import evidence_csv
from venturegraph.core.second_rater import JEV_COLUMNS, Answer, to_columns

Rate = Callable[[dict], dict[str, Answer]]
Say = Callable[[str], None]


def rate_csv(path: Path, rate: Rate, say: Say = print, again: bool = False) -> None:
    """Rates each unrated row, or every row with `again`, saving after each."""
    _, rows = evidence_csv.load(path, JEV_COLUMNS)
    pending = [i for i, row in enumerate(rows) if again or not row.get("jev_relationship")]
    say(f"{len(pending)} rows to rate.")
    for n, i in enumerate(pending, 1):
        rows = evidence_csv.update(path, {i: to_columns(rate(rows[i]))}, JEV_COLUMNS)
        say(f"  {n}/{len(pending)}  {rows[i]['vendor']} -> {rows[i]['customer']}")
