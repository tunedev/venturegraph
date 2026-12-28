import csv
import json
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from venturegraph.adapters.inbound import cycle_cli
from venturegraph.adapters.inbound.cycle_cli import imported_label_calls, run_cycle
from venturegraph.adapters.outbound.acp_judge import Reply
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
    assert manifest["prompts"]["jev"] == "edited"
    assert manifest["prompts"]["jev_imported"] == before.prompt_hash


GOOD = json.dumps(
    {
        q: {"choice": c, "evidence": "ING went live on Temenos.", "reason": "r"}
        for q, c in {
            "relationship": "implementation",
            "lifecycle_status": "active",
            "evidence_status": "supported",
            "institution_type": "unknown",
        }.items()
    }
)


class FakeJudge:
    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def __call__(self, text):
        self.prompts.append(text)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return Reply(reply, "claude-test", 7)


def judge_cycle(tmp_path, rows, judge, hour, limit=None):
    csv_path = tmp_path / "evidence.csv"
    write_csv(csv_path, rows)
    store = FileRunStore(tmp_path / "runs")
    settings = replace(load_settings(), runs_dir=tmp_path / "runs")
    report = run_cycle(
        csv_path,
        store,
        settings,
        steps=["rules", "judge"],
        against=None,
        state_of=lambda r: r["quote"],
        commit="abc",
        now=datetime(2026, 12, 28, hour, tzinfo=UTC),
        ask=judge,
        page_of=lambda r: r["quote"],
        limit=limit,
    )
    return [c for c in store.calls(report.parent.name) if c.step == "judge"]


def test_second_cycle_reuses_judge_answers(tmp_path):
    judge = FakeJudge(GOOD)
    [first] = judge_cycle(tmp_path, [rated()], judge, 10)
    [second] = judge_cycle(tmp_path, [rated()], judge, 11)
    assert len(judge.prompts) == 1
    assert (first.cache, second.cache) == ("miss", "hit")
    assert second.output == first.output
    assert first.output["evidence"]["relationship"] == "passed"
    assert first.output["model"] == "claude-test" and first.model == "opus"


def test_bad_reply_is_retried_once_then_failed(tmp_path):
    judge = FakeJudge("not json", "still not json")
    [call] = judge_cycle(tmp_path, [rated()], judge, 10)
    assert len(judge.prompts) == 2
    assert call.cache == "failed" and "no JSON" in call.output["error"]


def test_a_timeout_is_failed(tmp_path):
    [call] = judge_cycle(tmp_path, [rated()], FakeJudge(TimeoutError()), 10)
    assert call.cache == "failed" and call.output["error"] == "timed out"


def test_rule_failed_rows_are_not_judged(tmp_path):
    judge = FakeJudge(GOOD)
    [call] = judge_cycle(tmp_path, [rated(quote="Temenos went live.")], judge, 10)
    assert call.cache == "skipped" and judge.prompts == []


def test_limit_caps_judge_calls(tmp_path):
    rows = [rated(), rated(customer="ABN", quote="ABN went live on Temenos.")]
    judge = FakeJudge(GOOD)
    calls = judge_cycle(tmp_path, rows, judge, 10, limit=1)
    assert len(judge.prompts) == 1 and len(calls) == 1


def test_judge_stops_after_three_failures_in_a_row(tmp_path):
    rows = [rated(customer=f"ING{i}", quote=f"ING{i} went live on Temenos.") for i in range(5)]
    judge = FakeJudge(TimeoutError())
    calls = judge_cycle(tmp_path, rows, judge, 10)
    assert [c.cache for c in calls] == ["failed", "failed", "failed", "stopped"]
    report = (tmp_path / "runs" / "20261228T100000Z" / "report.md").read_text()
    assert "Stopped early: 3 failed calls in a row" in report


def test_agent_errors_count_as_failed(tmp_path):
    from acp import RequestError

    rows = [rated(customer=f"ING{i}", quote=f"ING{i} went live on Temenos.") for i in range(4)]
    judge = FakeJudge(RequestError(-32000, "usage limit reached"), ConnectionError("gone"))
    calls = judge_cycle(tmp_path, rows, judge, 10)
    assert [c.cache for c in calls] == ["failed", "failed", "failed", "stopped"]
    assert "usage limit reached" in calls[0].output["error"]
