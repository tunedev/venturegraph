from collections.abc import Callable
from pathlib import Path

from venturegraph.adapters.inbound import evidence_csv
from venturegraph.core.second_rater import agrees, audited

Say = Callable[[str], None]


def triage_csv(path: Path, threshold: float, share: float, say: Say = print) -> None:
    """Marks unlabelled rows the extractor and Jev agree on as auto, except the audit pick."""
    _, rows = evidence_csv.load(path, ["labelled_by"])
    agreed = [
        i for i, row in enumerate(rows) if not row.get("labelled_by") and agrees(row, threshold)
    ]
    auto = [i for i in agreed if not audited(rows[i], share)]
    if auto:
        rows = evidence_csv.update(
            path, {i: {"labelled_by": "auto"} for i in auto}, ["labelled_by"]
        )
    left = sum(1 for row in rows if not row.get("labelled_by"))
    say(f"{len(auto)} auto, {len(agreed) - len(auto)} audit, {left} left for you.")
