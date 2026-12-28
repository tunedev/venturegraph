"""A run's summary, and a markdown report comparing it with an earlier run."""

from collections import Counter, defaultdict
from typing import NamedTuple

from venturegraph.core.rules import CHECKS
from venturegraph.core.run_log import Call
from venturegraph.core.second_rater import QUESTIONS


class Summary(NamedTuple):
    rows: dict[str, dict[str, str]]
    rule_failures: dict[str, set[str]]
    labels: dict[str, dict[str, str]]
    cost_usd: dict[str, float]
    cache: dict[str, int]
    duplicates: set[str]
    judged: dict[str, int]
    evidence_failures: dict[str, set[str]]
    stop_reason: str
    judged_rows: set[str]


def summarise(calls: list[Call]) -> Summary:
    rows, labels = {}, {}
    failures = {check: set() for check in CHECKS}
    evidence_failures = {q: set() for q in QUESTIONS}
    stop_reason = ""
    judged_rows = set()
    cost = defaultdict(float)
    for call in calls:
        cost[call.step] += call.cost_usd
        if call.step == "rules":
            rows[call.row_id] = call.output["row"]
            for check in CHECKS:
                if not call.output["checks"][check][0]:
                    failures[check].add(call.row_id)
        elif call.step == "label":
            labels[call.row_id] = {q: answer[0] for q, answer in call.output.items()}
        elif call.step == "judge" and call.cache == "stopped":
            stop_reason = call.output["stopped"]
        elif call.step == "judge" and "evidence" in call.output:
            judged_rows.add(call.row_id)
            for q, status in call.output["evidence"].items():
                if status == "evidence_failed":
                    evidence_failures[q].add(call.row_id)
    cache = Counter(call.cache for call in calls)
    seen = Counter(call.row_id for call in calls if call.step == "rules")
    duplicates = {rid for rid, n in seen.items() if n > 1}
    judged = dict(Counter(call.cache for call in calls if call.step == "judge"))
    return Summary(
        rows,
        failures,
        labels,
        dict(cost),
        dict(cache),
        duplicates,
        judged,
        evidence_failures,
        stop_reason,
        judged_rows,
    )


def _delta(now: int, before: int) -> str:
    change = now - before
    return f"+{change}" if change > 0 else str(change)


def _failures(title: str, now: dict, before: dict | None, describe) -> list[str]:
    lines = [f"| {title} | failures | change |", "|---|---|---|"]
    for key, failing in now.items():
        change = _delta(len(failing), len(before[key])) if before else "-"
        lines.append(f"| {key} | {len(failing)} | {change} |")
    if before:
        lines.append("")
        for key, failing in now.items():
            lines += [
                f"- {key} started failing: {describe(r)}" for r in sorted(failing - before[key])
            ]
            lines += [
                f"- {key} stopped failing: {describe(r)}" for r in sorted(before[key] - failing)
            ]
    return lines


def _rule_section(current: Summary, previous: Summary | None, describe) -> list[str]:
    before = previous.rule_failures if previous else None
    return ["## Rule checks", ""] + _failures("check", current.rule_failures, before, describe)


def _judge_section(current: Summary, previous: Summary | None, describe) -> list[str]:
    n = current.judged
    counts = (
        f"Judged: {n.get('miss', 0)}, reused: {n.get('hit', 0)}, "
        f"failed: {n.get('failed', 0)}, skipped: {n.get('skipped', 0)}"
    )
    before = None
    if previous:
        # A row judged in only one of the two runs counts as unchanged.
        both = current.judged_rows & previous.judged_rows
        before = {
            q: (previous.evidence_failures[q] & both) | (now - both)
            for q, now in current.evidence_failures.items()
        }
    table = _failures("question", current.evidence_failures, before, describe)
    stopped = [f"Stopped early: {current.stop_reason}"] if current.stop_reason else []
    return ["", "## Judge", "", counts, *stopped, "", "Evidence check:", ""] + table


def _changed_rows(current: Summary, previous: Summary, describe) -> list[str]:
    lines = ["## Changed rows", ""]
    shared = current.labels.keys() & previous.labels.keys()
    for rid in sorted(shared - current.duplicates - previous.duplicates):
        old, new = previous.labels[rid], current.labels[rid]
        lines += [
            f"- {describe(rid)}: {q} {old.get(q, '')} -> {new[q]}"
            for q in new
            if old.get(q) != new[q]
        ]
    added = len(current.rows.keys() - previous.rows.keys())
    dropped = len(previous.rows.keys() - current.rows.keys())
    return lines + ["", f"Added: {added}", f"Dropped: {dropped}"]


def render(run_id: str, current: Summary, previous_id: str | None, previous: Summary | None) -> str:
    known = (previous.rows if previous else {}) | current.rows

    def describe(rid: str) -> str:
        row = known.get(rid, {})
        return f"{row.get('vendor', '')} / {row.get('customer', '')} / {row.get('url', '')} ({rid})"

    compared = f"Compared with {previous_id}" if previous else "First run: nothing to compare with"
    lines = [f"# Cycle {run_id}", "", compared, ""]
    lines += _rule_section(current, previous, describe)
    unlabelled = len(current.rows.keys() - current.labels.keys())
    lines += ["", "## Labels", "", f"Labelled: {len(current.labels)}", f"Unlabelled: {unlabelled}"]
    lines += [f"- Duplicate row: {describe(rid)}" for rid in sorted(current.duplicates)]
    if current.judged:
        lines += _judge_section(current, previous, describe)
    if previous:
        lines += [""] + _changed_rows(current, previous, describe)
    lines += ["", "## Cost", "", "| step | cost USD |", "|---|---|"]
    lines += [f"| {step} | {usd:.4f} |" for step, usd in sorted(current.cost_usd.items())]
    lines += ["", "Cache: " + ", ".join(f"{k} {v}" for k, v in sorted(current.cache.items()))]
    return "\n".join(lines) + "\n"
