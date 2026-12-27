"""A run's summary, and a markdown report comparing it with an earlier run."""

from collections import Counter, defaultdict
from typing import NamedTuple

from venturegraph.core.rules import CHECKS
from venturegraph.core.run_log import Call


class Summary(NamedTuple):
    rows: dict[str, dict[str, str]]
    rule_failures: dict[str, set[str]]
    labels: dict[str, dict[str, str]]
    cost_usd: dict[str, float]
    cache: dict[str, int]
    duplicates: set[str]


def summarise(calls: list[Call]) -> Summary:
    rows, labels = {}, {}
    failures = {check: set() for check in CHECKS}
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
    cache = Counter(call.cache for call in calls)
    seen = Counter(call.row_id for call in calls if call.step == "rules")
    duplicates = {rid for rid, n in seen.items() if n > 1}
    return Summary(rows, failures, labels, dict(cost), dict(cache), duplicates)


def _delta(now: int, before: int) -> str:
    change = now - before
    return f"+{change}" if change > 0 else str(change)


def _rule_section(current: Summary, previous: Summary | None, describe) -> list[str]:
    lines = ["## Rule checks", "", "| check | failures | change |", "|---|---|---|"]
    for check in CHECKS:
        now = current.rule_failures[check]
        change = _delta(len(now), len(previous.rule_failures[check])) if previous else "-"
        lines.append(f"| {check} | {len(now)} | {change} |")
    if previous:
        lines.append("")
        for check in CHECKS:
            now, before = current.rule_failures[check], previous.rule_failures[check]
            lines += [f"- {check} started failing: {describe(r)}" for r in sorted(now - before)]
            lines += [f"- {check} stopped failing: {describe(r)}" for r in sorted(before - now)]
    return lines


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
    if previous:
        lines += [""] + _changed_rows(current, previous, describe)
    lines += ["", "## Cost", "", "| step | cost USD |", "|---|---|"]
    lines += [f"| {step} | {usd:.4f} |" for step, usd in sorted(current.cost_usd.items())]
    lines += ["", "Cache: " + ", ".join(f"{k} {v}" for k, v in sorted(current.cache.items()))]
    return "\n".join(lines) + "\n"
