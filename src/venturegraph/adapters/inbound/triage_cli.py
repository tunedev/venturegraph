from collections.abc import Callable
from pathlib import Path

from venturegraph.adapters.inbound import evidence_csv
from venturegraph.core.second_rater import machine_label, triage

Say = Callable[[str], None]
COLUMNS = [
    "labelled_by",
    "triage",
    "relationship_type",
    "unclassified_reason",
    "lifecycle_status",
    "evidence_status",
    "fi_qualifies",
]


def _cells(row: dict, decision: str) -> dict:
    auto = machine_label(row) | {"labelled_by": "auto"} if decision == "auto" else {}
    return {"triage": decision} | auto


def triage_csv(path: Path, threshold: float, share: float, say: Say = print) -> None:
    """Records a triage decision on each undecided row; auto rows get the agreed label."""
    _, rows = evidence_csv.load(path, COLUMNS)
    decisions = {
        i: decision
        for i, row in enumerate(rows)
        if not row.get("triage") and (decision := triage(row, threshold, share))
    }
    if decisions:
        changes = {i: _cells(rows[i], decision) for i, decision in decisions.items()}
        rows = evidence_csv.update(path, changes, COLUMNS)
    counts = {kind: list(decisions.values()).count(kind) for kind in ("auto", "audit")}
    left = sum(1 for row in rows if not row.get("labelled_by"))
    say(f"{counts['auto']} auto, {counts['audit']} audit, {left} left for you.")
