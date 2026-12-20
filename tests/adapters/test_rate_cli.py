import csv

import pytest

from venturegraph.adapters.inbound.rate_cli import rate_csv
from venturegraph.core.second_rater import JEV_COLUMNS, LLM_COLUMNS, llm_columns, to_columns

ANSWERS = {
    "relationship": ("poc", 0.62),
    "lifecycle_status": ("active", 0.91),
    "evidence_status": ("supported", 0.97),
    "institution_type": ("yes", 1.0),
}
CELLS = to_columns(ANSWERS)
ROW = {"vendor": "V", "customer": "C", "quote": "q", "url": "u", "relationship_type": ""}


def _csv(tmp_path, rows):
    path = tmp_path / "evidence.csv"
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list({k: None for r in rows for k in r}))
        writer.writeheader()
        writer.writerows(rows)
    return path


def _read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def test_rating_fills_the_jev_columns_and_leaves_the_label(tmp_path):
    path = _csv(tmp_path, [ROW])
    rate_csv(path, lambda row: CELLS, JEV_COLUMNS, say=lambda text: None)
    row = _read(path)[0]
    assert [c for c in JEV_COLUMNS if row[c]] == JEV_COLUMNS
    assert row["jev_relationship"] == "poc"
    assert row["relationship_type"] == ""


def test_rated_rows_are_skipped_unless_again(tmp_path):
    path = _csv(tmp_path, [ROW])
    rate_csv(path, lambda row: CELLS, JEV_COLUMNS, say=lambda text: None)
    calls = []
    rate = lambda row: calls.append(row) or CELLS  # noqa: E731
    rate_csv(path, rate, JEV_COLUMNS, say=lambda text: None)
    assert calls == []
    rate_csv(path, rate, JEV_COLUMNS, say=lambda text: None, again=True)
    assert len(calls) == 1


def test_a_failure_keeps_the_rows_rated_before_it(tmp_path):
    path = _csv(tmp_path, [ROW, ROW | {"customer": "D"}])

    def rate(row):
        if row["customer"] == "D":
            raise RuntimeError("down")
        return CELLS

    with pytest.raises(RuntimeError):
        rate_csv(path, rate, JEV_COLUMNS, say=lambda text: None)
    assert [r["jev_relationship"] for r in _read(path)] == ["poc", ""]


def test_a_label_saved_by_another_command_mid_run_is_kept(tmp_path):
    path = _csv(tmp_path, [ROW, ROW | {"customer": "D"}])

    def rate(row):
        rows = _read(path)
        rows[1]["relationship_type"] = "implementation"
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return CELLS

    rate_csv(path, rate, JEV_COLUMNS, say=lambda text: None)
    rows = _read(path)
    assert rows[1]["relationship_type"] == "implementation"
    assert [r["jev_relationship"] for r in rows] == ["poc", "poc"]


def test_the_second_model_rates_rows_jev_has_already_rated(tmp_path):
    path = _csv(tmp_path, [ROW | CELLS])
    llm = llm_columns({q: "unknown" for q in ANSWERS})
    rate_csv(path, lambda row: llm, LLM_COLUMNS, say=lambda text: None)
    row = _read(path)[0]
    assert row["llm_lifecycle_status"] == "unknown"
    assert row["jev_relationship"] == "poc"
