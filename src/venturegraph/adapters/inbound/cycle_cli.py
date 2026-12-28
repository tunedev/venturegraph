"""One improvement cycle: rule checks and labels logged into a run, then a compared report."""

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from venturegraph.adapters.inbound import evidence_csv
from venturegraph.adapters.outbound.run_store import FileRunStore
from venturegraph.config import Settings
from venturegraph.core.report import render, summarise
from venturegraph.core.rules import check_rows
from venturegraph.core.run_log import Call, content_hash, row_id
from venturegraph.core.second_rater import QUESTIONS

STEPS = ["rules", "label"]


def jev_prompt_hash() -> str:
    return content_hash(json.dumps(QUESTIONS, sort_keys=True))


def rule_calls(rows: list[dict], threshold: int, phrases: list[str]) -> list[Call]:
    checks = check_rows(rows, threshold, phrases)
    return [
        Call(
            "rules",
            row_id(row),
            "",
            "",
            "",
            {
                "row": {k: row[k] for k in ("vendor", "customer", "url")},
                "checks": checks[row_id(row)],
            },
            0.0,
            0.0,
            "none",
        )
        for row in rows
    ]


def imported_label_calls(
    rows: list[dict], state_of: Callable[[dict], str], model: str, prompt: str
) -> list[Call]:
    """Jev's answers already in the CSV, logged as a label step marked imported under prompt."""
    return [
        Call(
            "label",
            row_id(row),
            prompt,
            model,
            content_hash(state_of(row)),
            {q: [row[f"jev_{q}"], float(row[f"jev_confidence_{q}"])] for q in QUESTIONS},
            0.0,
            0.0,
            "imported",
        )
        for row in rows
        if row.get("jev_relationship", "").strip()
    ]


def run_cycle(
    csv_path: Path,
    store: FileRunStore,
    settings: Settings,
    *,
    steps: list[str],
    against: str | None,
    state_of: Callable[[dict], str],
    commit: str,
    now: datetime,
) -> Path:
    unknown = [step for step in steps if step not in STEPS]
    if unknown:
        raise ValueError(f"unknown step: {', '.join(unknown)}; known steps: {', '.join(STEPS)}")
    run_id = now.strftime("%Y%m%dT%H%M%SZ")
    previous_id = against or store.latest_before(run_id)
    previous = summarise(store.calls(previous_id)) if previous_id else None
    imported_prompt = store.pin("jev_imported", jev_prompt_hash())
    store.create(
        {
            "run_id": run_id,
            "started_at": now.isoformat(),
            "commit": commit,
            "settings": settings.effective(),
            "input_hash": content_hash(csv_path.read_bytes().decode()),
            "prompts": {"jev": jev_prompt_hash(), "jev_imported": imported_prompt},
            "steps": steps,
        }
    )
    _, rows = evidence_csv.load(csv_path, [])
    if "rules" in steps:
        threshold, phrases = settings.listing_page_threshold, settings.comparison_phrases
        store.append(run_id, rule_calls(rows, threshold, phrases))
    if "label" in steps:
        store.append(
            run_id, imported_label_calls(rows, state_of, settings.jev_model, imported_prompt)
        )
    text = render(run_id, summarise(store.calls(run_id)), previous_id, previous)
    return store.write_report(run_id, text)
