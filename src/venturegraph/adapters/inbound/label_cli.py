import re
from collections.abc import Callable
from pathlib import Path

from venturegraph.adapters.inbound import evidence_csv
from venturegraph.core.labelling import (
    DECISION_ORDER,
    FALLBACK,
    Label,
    allowed_lifecycles,
    cue_tips,
    evidence_options,
    validate,
)
from venturegraph.core.registry import in_fi_jurisdiction
from venturegraph.core.second_rater import flag, human_answers, review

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


def _show_jev(row: dict, threshold: float, say: Say) -> None:
    verdicts = review(row, threshold)
    for question, human in human_answers(row).items() if verdicts else ():
        jev, confidence = row[f"jev_{question}"], row[f"jev_confidence_{question}"]
        say(f"  jev: {question} {jev} ({confidence}) - you {human}  {verdicts[question]}")


def _show(row: dict, threshold: float, say: Say) -> None:
    say(f"\n{row['vendor']} -> {row['customer']}")
    say(f"  url:   {row['url']}")
    say(f"  quote: {row['quote']}")
    say(
        f"  date in text: {row['published_at'] or '-'}   metadata date: "
        f"{row['metadata_published_at'] or '-'}"
    )
    if _done(row):
        say(f"  current: {_summary(row)}  country={row['customer_country'] or '-'}")
    if row.get("customer_lei") and row["customer_lei"] != "none":
        say(
            f"  registry: {row['registry_name']} ({row['registry_country']}) "
            f"{row['customer_lei']}   wrong? venturegraph registry --rematch NAME"
        )
    _show_jev(row, threshold, say)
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


_TYPE_HINT = (
    "institution type: yes = bank, insurer, payment or e-money institution, exchange or "
    "asset manager"
)


def _three_way(prompt: str, ask: Ask) -> str:
    while (reply := ask(f"{prompt} [y/n/u] ").strip().lower()) not in ("y", "n", "u"):
        pass
    return {"y": "yes", "n": "no", "u": "unknown"}[reply]


def _fi(row: dict, ask: Ask, say: Say) -> str:
    registry_country = row.get("registry_country")
    if not registry_country:
        say(f"  {_FI_HINT}")
        return _three_way("fi_qualifies", ask)
    if not in_fi_jurisdiction(registry_country):
        say(f"  fi_qualifies: no (registry country {registry_country} is outside EEA/UK/CH)")
        return "no"
    say(f"  registry country {registry_country} is in EEA/UK/CH. {_TYPE_HINT}")
    return _three_way("institution type qualifies", ask)


def _country(row: dict, ask: Ask) -> str:
    if row.get("registry_country"):
        return row["registry_country"]
    reply = ask(f"customer_country [{row['customer_country']}] ").strip().upper()
    return reply or row["customer_country"]


def _published(row: dict, ask: Ask) -> str:
    prompt = "published_at: Enter keeps current, m = metadata date, - = none, or YYYY-MM-DD "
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


def label_row(row: dict, ask: Ask, say: Say, threshold: float = 0.8) -> dict:
    """Walks one row through the guide's questions until the label is valid.

    The second rater's answers are shown only for a row that already has a human label.
    """
    while True:
        _show(row, threshold, say)
        relationship, reason = _decide(ask)
        lifecycles = allowed_lifecycles(relationship)
        lifecycle = _choose("lifecycle_status", lifecycles, ask, say) if lifecycles else ""
        evidence = _choose("evidence_status", evidence_options(relationship, reason), ask, say)
        fi = _fi(row, ask, say)
        country = _country(row, ask)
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


_HELP = (
    "number = label or relabel that row  Enter = next unlabelled  n/p = page  "
    "t/d/a/x = todo/done/all/jev review  /text = search, / clears  q = quit"
)


def _status(row: dict) -> str:
    return {"human": "done", "auto": "auto"}.get(row.get("labelled_by", ""), "todo")


def _todo(row: dict) -> bool:
    return _status(row) == "todo"


def _done(row: dict) -> bool:
    return _status(row) == "done"


def _summary(row: dict) -> str:
    if not _done(row):
        return ""
    parts = [row["relationship_type"], row.get("lifecycle_status"), row.get("evidence_status")]
    return " / ".join(p for p in parts if p) + f"  fi={row.get('fi_qualifies') or '-'}"


def _in_view(row: dict, status: str, threshold: float) -> bool:
    if status == "review":
        return flag(row, threshold) in ("disagree", "low")
    return status == "all" or _status(row) == status


def _visible(rows: list[dict], status: str, search: str, threshold: float) -> list[int]:
    return [
        i
        for i, row in enumerate(rows)
        if _in_view(row, status, threshold)
        and search in f"{row['vendor']} {row['customer']}".lower()
    ]


def _render(
    rows: list[dict], shown: list[int], page: int, pages: int, threshold: float, say: Say
) -> None:
    todo = sum(_todo(row) for row in rows)
    say(f"\n{todo} of {len(rows)} rows to label   page {page + 1}/{pages}")
    for i in shown:
        status = _status(rows[i])
        name = f"{rows[i]['vendor']} -> {rows[i]['customer']}"
        verdict = flag(rows[i], threshold)
        jev = f"  jev={verdict}" if verdict else ""
        say(f"  {i + 1:>3}  {status}  {name[:60]:<60}  {_summary(rows[i])}{jev}")
    say(_HELP)


def label_csv(
    path: Path, ask: Ask = input, say: Say = print, page_size: int = 10, threshold: float = 0.8
) -> None:
    """Pages through the rows and labels or relabels the one picked, saving after each.

    Once saved, a rated row shows the second rater's answers beside the label.
    """
    _, rows = evidence_csv.load(path, LABEL_COLUMNS)
    status, search, page = "all", "", 0
    while True:
        visible = _visible(rows, status, search, threshold)
        pages = max(1, -(-len(visible) // page_size))
        page = min(page, pages - 1)
        shown = visible[page * page_size : (page + 1) * page_size]
        _render(rows, shown, page, pages, threshold, say)
        reply = ask("> ").strip()
        if reply == "q":
            return
        if reply in ("n", "p"):
            page = max(0, page + (1 if reply == "n" else -1))
        elif reply in ("t", "d", "a", "x"):
            status, page = {"t": "todo", "d": "done", "a": "all", "x": "review"}[reply], 0
        elif reply.startswith("/"):
            search, page = reply[1:].strip().lower(), 0
        elif reply == "" or (reply.isdigit() and 1 <= int(reply) <= len(rows)):
            pick = int(reply) - 1 if reply else next((i for i in visible if _todo(rows[i])), None)
            if pick is None:
                say("No unlabelled rows in this view.")
                continue
            labelled = label_row(rows[pick], ask, say, threshold)
            cells = evidence_csv.changed(rows[pick], labelled)
            rows = evidence_csv.update(path, {pick: cells}, LABEL_COLUMNS)
            _show_jev(rows[pick], threshold, say)
