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
