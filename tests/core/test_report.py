from venturegraph.core.report import render, summarise
from venturegraph.core.rules import CHECKS
from venturegraph.core.run_log import Call
from venturegraph.core.second_rater import QUESTIONS


def rules_call(rid, failing=()):
    row = {"vendor": "Temenos", "customer": f"Bank {rid}", "url": f"https://a.com/{rid}"}
    checks = {c: [c not in failing, ""] for c in CHECKS}
    return Call("rules", rid, "", "", "", {"row": row, "checks": checks}, 0.0, 0.0, "none")


def label_call(rid, relationship):
    output = {q: ["x", 0.9] for q in QUESTIONS} | {"relationship": [relationship, 0.9]}
    return Call("label", rid, "p", "jev-1.14.0", "i", output, 0.0, 0.0, "imported")


def test_summarise_counts_failures_and_unlabelled():
    s = summarise([rules_call("a", ["has_date"]), rules_call("b"), label_call("a", "mention")])
    assert s.rule_failures["has_date"] == {"a"} and set(s.rows) == {"a", "b"}
    assert set(s.labels) == {"a"} and s.cache["imported"] == 1


def test_first_run_says_so():
    s = summarise([rules_call("a")])
    text = render("r1", s, None, None)
    assert "First run: nothing to compare with" in text


def test_report_shows_delta_and_changed_rows():
    before = summarise([rules_call("a"), label_call("a", "mention")])
    after = summarise(
        [rules_call("a", ["has_date"]), rules_call("b"), label_call("a", "implementation")]
    )
    text = render("r2", after, "r1", before)
    assert "| has_date | 1 | +1 |" in text
    assert (
        "- Temenos / Bank a / https://a.com/a (a): relationship mention -> implementation" in text
    )
    assert "Added: 1" in text and "Dropped: 0" in text


def test_report_names_rows_that_started_and_stopped_failing():
    before = summarise([rules_call("a", ["has_date"]), rules_call("b")])
    after = summarise([rules_call("a"), rules_call("b", ["has_date"])])
    text = render("r2", after, "r1", before)
    assert "- has_date started failing: Temenos / Bank b / https://a.com/b (b)" in text
    assert "- has_date stopped failing: Temenos / Bank a / https://a.com/a (a)" in text


def test_report_names_duplicate_rows_and_skips_their_label_changes():
    before = summarise([rules_call("a"), rules_call("a"), label_call("a", "mention")])
    after = summarise(
        [
            rules_call("a"),
            rules_call("a"),
            label_call("a", "mention"),
            label_call("a", "procurement"),
        ]
    )
    text = render("r2", after, "r1", before)
    assert after.duplicates == {"a"}
    assert "- Duplicate row: Temenos / Bank a / https://a.com/a (a)" in text
    assert "relationship mention -> procurement" not in text


def judge_call(rid, cache="miss", failing=()):
    evidence = {q: "evidence_failed" if q in failing else "passed" for q in QUESTIONS}
    output = {"answers": {}, "evidence": evidence} if cache in ("miss", "hit") else {}
    return Call("judge", rid, "p", "opus", "i", output, 0.0, 1.0, cache)


def test_judge_counts():
    calls = [rules_call(r) for r in "abcd"] + [
        judge_call("a"),
        judge_call("b", "hit", ["relationship"]),
        judge_call("c", "failed"),
        judge_call("d", "skipped"),
    ]
    text = render("r1", summarise(calls), None, None)
    assert "Judged: 1, reused: 1, failed: 1, skipped: 1" in text
    assert "| relationship | 1 | - |" in text and "| institution_type | 0 | - |" in text


def test_evidence_failure_changes_are_named():
    calls = [rules_call("a"), rules_call("b")]
    before = summarise(calls + [judge_call("a", failing=["relationship"]), judge_call("b")])
    after = summarise(calls + [judge_call("a"), judge_call("b", failing=["relationship"])])
    text = render("r2", after, "r1", before)
    assert "| relationship | 1 | 0 |" in text
    assert "- relationship started failing: Temenos / Bank b / https://a.com/b (b)" in text
    assert "- relationship stopped failing: Temenos / Bank a / https://a.com/a (a)" in text


def test_no_judge_section_without_judge_calls():
    assert "## Judge" not in render("r1", summarise([rules_call("a")]), None, None)


def test_evidence_changes_only_compare_rows_judged_in_both_runs():
    before = summarise([rules_call("a"), rules_call("b"), judge_call("a")])
    after = summarise(
        [
            rules_call("a"),
            rules_call("b"),
            judge_call("a", failing=["relationship"]),
            judge_call("b", failing=["relationship"]),
        ]
    )
    text = render("r2", after, "r1", before)
    assert "- relationship started failing: Temenos / Bank a / https://a.com/a (a)" in text
    assert "Bank b" not in text.split("## Judge")[1].split("## Changed")[0]
    assert "| relationship | 2 | +1 |" in text
