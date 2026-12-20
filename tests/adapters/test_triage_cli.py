import csv

from venturegraph.adapters.inbound.triage_cli import triage_csv
from venturegraph.core.second_rater import to_columns

LABEL = {
    "vendor": "V",
    "customer": "C",
    "url": "u",
    "labelled_by": "",
    "relationship_type": "implementation",
    "unclassified_reason": "",
    "lifecycle_status": "active",
    "evidence_status": "supported",
    "fi_qualifies": "yes",
    "registry_country": "GB",
}
AGREE = {
    "relationship": ("implementation", 0.97),
    "lifecycle_status": ("active", 0.9),
    "evidence_status": ("supported", 0.95),
    "institution_type": ("yes", 0.99),
}
UNRATED = {c: "" for c in to_columns(AGREE)}


def _csv(tmp_path):
    rows = [
        LABEL | to_columns(AGREE),
        LABEL | {"customer": "D"} | to_columns(AGREE | {"relationship": ("poc", 0.97)}),
        LABEL | {"customer": "E"} | UNRATED,
        LABEL | {"customer": "F", "labelled_by": "human"} | to_columns(AGREE),
    ]
    path = tmp_path / "evidence.csv"
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


def _labelled_by(path):
    with path.open() as f:
        return [row["labelled_by"] for row in csv.DictReader(f)]


def test_agreeing_rows_become_auto_and_the_rest_stay_for_the_human(tmp_path):
    path, lines = _csv(tmp_path), []
    triage_csv(path, 0.8, 0.0, say=lines.append)
    assert _labelled_by(path) == ["auto", "", "", "human"]
    assert lines[-1] == "1 auto, 0 audit, 2 left for you."


def test_audit_rows_stay_unlabelled(tmp_path):
    path, lines = _csv(tmp_path), []
    triage_csv(path, 0.8, 1.0, say=lines.append)
    assert _labelled_by(path) == ["", "", "", "human"]
    assert lines[-1] == "0 auto, 1 audit, 3 left for you."


def test_a_second_run_changes_nothing(tmp_path):
    path, lines = _csv(tmp_path), []
    triage_csv(path, 0.8, 0.0, say=lambda text: None)
    before = path.read_bytes()
    triage_csv(path, 0.8, 0.0, say=lines.append)
    assert path.read_bytes() == before
    assert lines[-1] == "0 auto, 0 audit, 2 left for you."


def _column(path, name):
    with path.open() as f:
        return [row[name] for row in csv.DictReader(f)]


def test_each_rated_or_human_row_records_its_triage_decision(tmp_path):
    path = _csv(tmp_path)
    triage_csv(path, 0.8, 0.0, say=lambda text: None)
    assert _column(path, "triage") == ["auto", "human", "", "human"]


def test_an_audit_row_stays_audit_when_the_share_changes(tmp_path):
    path = _csv(tmp_path)
    triage_csv(path, 0.8, 1.0, say=lambda text: None)
    triage_csv(path, 0.8, 0.0, say=lambda text: None)
    assert _column(path, "triage")[0] == "audit"
    assert _labelled_by(path)[0] == ""


def test_a_human_row_reset_to_todo_is_not_auto_labelled(tmp_path):
    path = _csv(tmp_path)
    triage_csv(path, 0.8, 0.0, say=lambda text: None)
    with path.open() as f:
        rows = list(csv.DictReader(f))
    rows[3]["labelled_by"] = ""
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    triage_csv(path, 0.8, 0.0, say=lambda text: None)
    assert _labelled_by(path)[3] == ""
