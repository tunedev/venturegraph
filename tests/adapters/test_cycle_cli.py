import csv
import json
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from venturegraph.adapters.inbound import cycle_cli
from venturegraph.adapters.inbound.cycle_cli import imported_label_calls, run_cycle
from venturegraph.adapters.outbound.run_store import FileRunStore
from venturegraph.config import load_settings
from venturegraph.core.run_log import row_id
from venturegraph.core.second_rater import QUESTIONS


def write_csv(path, rows):
    columns = sorted({k for r in rows for k in r})
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def rated(**cells):
    jev = {f"jev_{q}": "mention" if q == "relationship" else "unknown" for q in QUESTIONS}
    conf = {f"jev_confidence_{q}": "0.9" for q in QUESTIONS}
    base = {
        "url": "https://a.com/1",
        "vendor": "Temenos",
        "customer": "ING",
        "quote": "ING went live on Temenos.",
        "published_at": "2025-03-01",
    }
    return base | jev | conf | cells


def test_unrated_rows_are_not_imported():
    rows = [rated(), rated(customer="ABN", jev_relationship="")]
    calls = imported_label_calls(rows, lambda r: "state", "jev-1.14.0", "p1")
    assert [c.row_id for c in calls] == [row_id(rows[0])]
    assert calls[0].output["relationship"] == ["mention", 0.9] and calls[0].cache == "imported"


def test_two_cycles_write_a_compared_report(tmp_path):
    csv_path = tmp_path / "evidence.csv"
    write_csv(csv_path, [rated(), rated(customer="ABN", quote="ABN", jev_relationship="")])
    store = FileRunStore(tmp_path / "runs")
    settings = replace(load_settings(), runs_dir=tmp_path / "runs")
    common = dict(steps=["rules", "label"], against=None, state_of=lambda r: "s", commit="abc")
    first = run_cycle(
        csv_path, store, settings, now=datetime(2026, 12, 26, 10, tzinfo=UTC), **common
    )
    second = run_cycle(
        csv_path, store, settings, now=datetime(2026, 12, 26, 11, tzinfo=UTC), **common
    )
    assert "First run" in first.read_text()
    text = second.read_text()
    assert "Compared with 20261226T100000Z" in text
    assert "| quote_names_both | 1 | 0 |" in text
    manifest = json.loads((second.parent / "manifest.json").read_text())
    assert manifest["commit"] == "abc" and manifest["settings"]["typesafe_api_key"] in ("", "***")


def test_unknown_step_is_refused(tmp_path):
    csv_path = tmp_path / "evidence.csv"
    write_csv(csv_path, [rated()])
    store = FileRunStore(tmp_path / "runs")
    with pytest.raises(ValueError, match="unknown step: rule"):
        run_cycle(
            csv_path,
            store,
            load_settings(),
            steps=["rule"],
            against=None,
            state_of=lambda r: "s",
            commit="abc",
            now=datetime(2026, 12, 26, 10, tzinfo=UTC),
        )
    assert not (tmp_path / "runs").exists()


def test_against_a_missing_run_is_refused_before_a_run_is_made(tmp_path):
    csv_path = tmp_path / "evidence.csv"
    write_csv(csv_path, [rated()])
    store = FileRunStore(tmp_path / "runs")
    with pytest.raises(FileNotFoundError, match="no run 2026XXXX"):
        run_cycle(
            csv_path,
            store,
            load_settings(),
            steps=["rules"],
            against="2026XXXX",
            state_of=lambda r: "s",
            commit="abc",
            now=datetime(2026, 12, 26, 10, tzinfo=UTC),
        )
    assert not (tmp_path / "runs").exists()


def test_imported_answers_keep_the_prompt_hash_of_the_first_import(tmp_path, monkeypatch):
    csv_path = tmp_path / "evidence.csv"
    write_csv(csv_path, [rated()])
    store = FileRunStore(tmp_path / "runs")
    settings = replace(load_settings(), runs_dir=tmp_path / "runs")
    common = dict(steps=["label"], against=None, state_of=lambda r: "s", commit="abc")
    first = run_cycle(
        csv_path, store, settings, now=datetime(2026, 12, 26, 10, tzinfo=UTC), **common
    )
    monkeypatch.setattr(cycle_cli, "jev_prompt_hash", lambda: "edited")
    second = run_cycle(
        csv_path, store, settings, now=datetime(2026, 12, 26, 11, tzinfo=UTC), **common
    )
    [before] = store.calls(first.parent.name)
    [after] = store.calls(second.parent.name)
    assert after.prompt_hash == before.prompt_hash != "edited"
    manifest = json.loads((second.parent / "manifest.json").read_text())
    assert manifest["prompts"] == {"jev": "edited", "jev_imported": before.prompt_hash}
