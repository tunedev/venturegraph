from collections.abc import Callable
from pathlib import Path

from venturegraph.adapters.inbound import evidence_csv
from venturegraph.core.second_rater import triage

Say = Callable[[str], None]
COLUMNS = ["labelled_by", "triage"]


def _cells(decision: str) -> dict:
    auto = {"labelled_by": "auto"} if decision == "auto" else {}
    return {"triage": decision} | auto


def triage_csv(path: Path, threshold: float, share: float, say: Say = print) -> None:
    """Records a triage decision on each undecided row; auto rows get labelled_by=auto."""
    _, rows = evidence_csv.load(path, COLUMNS)
    decisions = {
        i: decision
        for i, row in enumerate(rows)
        if not row.get("triage") and (decision := triage(row, threshold, share))
    }
    if decisions:
        changes = {i: _cells(decision) for i, decision in decisions.items()}
        rows = evidence_csv.update(path, changes, COLUMNS)
    counts = {kind: list(decisions.values()).count(kind) for kind in ("auto", "audit")}
    left = sum(1 for row in rows if not row.get("labelled_by"))
    say(f"{counts['auto']} auto, {counts['audit']} audit, {left} left for you.")
