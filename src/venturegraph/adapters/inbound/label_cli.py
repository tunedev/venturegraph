import csv
import re
from collections.abc import Callable
from pathlib import Path

from venturegraph.core.labelling import (
    DECISION_ORDER,
    FALLBACK,
    Label,
    allowed_lifecycles,
    cue_tips,
    evidence_options,
    validate,
)

Ask = Callable[[str], str]
Say = Callable[[str], None]

LABEL_COLUMNS = [
    "relationship_type",
    "unclassified_reason",
    "lifecycle_status",
    "evidence_status",
    "fi_qualifies",
    "labelled_by",
]
_FI_HINT = (
    "fi_qualifies: yes = bank, insurer, payment or e-money institution, exchange or asset "
    "manager whose named legal entity is in the EEA, UK or Switzerland"
)


def _show(row: dict, say: Say) -> None:
    say(f"\n{row['vendor']} -> {row['customer']}")
    say(f"  url:   {row['url']}")
    say(f"  quote: {row['quote']}")
    say(
        f"  date in text: {row['published_at'] or '-'}   metadata date: "
        f"{row['metadata_published_at'] or '-'}"
    )
    for tip in cue_tips(row["quote"]):
        say(f"  tip: {tip}")


def _yes(question: str, ask: Ask) -> bool:
    while (reply := ask(f"{question} [y/n] ").strip().lower()) not in ("y", "n"):
        pass
    return reply == "y"


def _decide(ask: Ask) -> tuple[str, str | None]:
    for question, outcome in DECISION_ORDER:
        if _yes(question, ask):
            return outcome
    return FALLBACK


def _choose(name: str, options: list[str], ask: Ask, say: Say) -> str:
    if len(options) == 1:
        say(f"  {name}: {options[0]} (only option)")
        return options[0]
    menu = "  ".join(f"{i}={option}" for i, option in enumerate(options, 1))
    while not (reply := ask(f"{name}: {menu} ").strip()).isdigit() or not (
        1 <= int(reply) <= len(options)
    ):
        pass
    return options[int(reply) - 1]


def _fi(ask: Ask, say: Say) -> str:
    say(f"  {_FI_HINT}")
    while (reply := ask("fi_qualifies [y/n/u] ").strip().lower()) not in ("y", "n", "u"):
        pass
    return {"y": "yes", "n": "no", "u": "unknown"}[reply]


def _published(row: dict, ask: Ask) -> str:
    prompt = "published_at: Enter keeps the text date, m = metadata date, - = none, or YYYY-MM-DD "
    while True:
        reply = ask(prompt).strip()
        if reply == "":
            return row["published_at"]
        if reply == "m":
            return row["metadata_published_at"]
        if reply == "-":
            return ""
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", reply):
            return reply


def label_row(row: dict, ask: Ask, say: Say) -> dict:
    """Walks one row through the guide's questions until the label is valid."""
    while True:
        _show(row, say)
        relationship, reason = _decide(ask)
        lifecycles = allowed_lifecycles(relationship)
        lifecycle = _choose("lifecycle_status", lifecycles, ask, say) if lifecycles else ""
        evidence = _choose("evidence_status", evidence_options(relationship, reason), ask, say)
        fi = _fi(ask, say)
        country = ask(f"customer_country [{row['customer_country']}] ").strip().upper()
        country = country or row["customer_country"]
        label = Label(relationship, reason, lifecycle or None, evidence, fi, country or None)
        problems = validate(label)
        if not problems:
            return row | {
                "relationship_type": relationship,
                "unclassified_reason": reason or "",
                "lifecycle_status": lifecycle,
                "evidence_status": evidence,
                "fi_qualifies": fi,
                "customer_country": country,
                "published_at": _published(row, ask),
                "labelled_by": "human",
            }
        for problem in problems:
            say(f"  problem: {problem}")
        say("  Relabel this row.")


def label_csv(path: Path, ask: Ask = input, say: Say = print) -> None:
    """Labels every row without labelled_by, saving the file after each row."""
    with path.open() as f:
        reader = csv.DictReader(f)
        columns = list(reader.fieldnames or [])
        rows = list(reader)
    columns += [c for c in LABEL_COLUMNS if c not in columns]
    todo = [i for i, row in enumerate(rows) if not row.get("labelled_by")]
    say(f"{len(todo)} of {len(rows)} rows to label. Ctrl-C stops; progress is saved.")
    for n, i in enumerate(todo, 1):
        say(f"\n[{n}/{len(todo)}]")
        rows[i] = label_row(rows[i], ask, say)
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)
