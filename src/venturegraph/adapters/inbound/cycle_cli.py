"""One improvement cycle: rule checks and labels logged into a run, then a compared report."""

import json
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from acp import RequestError

from venturegraph.adapters.inbound import evidence_csv
from venturegraph.adapters.outbound.acp_judge import Reply
from venturegraph.adapters.outbound.run_store import FileRunStore
from venturegraph.config import Settings
from venturegraph.core.judging import check_evidence, judge_prompt, parse, prompt_text
from venturegraph.core.report import render, summarise
from venturegraph.core.rules import check_rows
from venturegraph.core.run_log import Call, content_hash, row_id
from venturegraph.core.second_rater import QUESTIONS

STEPS = ["rules", "label", "judge"]
GUIDE = Path("evaluations/annotation_guide.md")
_MOOT = ("quote_names_both", "comparison_only")
STOP_AFTER = 3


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


def _judged(row: dict, ask: Callable[[str], Reply], text: str, page: str) -> tuple[dict, str]:
    """The judge's answers and their evidence check, with one retry on an unreadable reply."""
    error = ""
    for _ in range(2):
        try:
            reply = ask(text)
        except TimeoutError:
            return {"error": "timed out"}, "failed"
        except (RequestError, OSError) as e:
            return {"error": f"{type(e).__name__}: {e}"}, "failed"
        try:
            answers = parse(reply.text)
        except ValueError as e:
            error = str(e)
            continue
        evidence = check_evidence(answers, page, row["vendor"], row["customer"])
        output = {"answers": answers, "evidence": evidence}
        return output | {"model": reply.model, "tokens": reply.tokens}, "miss"
    return {"error": error}, "failed"


def judge_calls(
    rows: list[dict],
    settings: Settings,
    prompt: str,
    *,
    ask: Callable[[str], Reply],
    state_of: Callable[[dict], str],
    page_of: Callable[[dict], str],
    cached: dict,
    limit: int | None,
):
    """One judge call per row, yielded as each finishes; rule-failed rows are skipped.

    Stops with a "stopped" call after STOP_AFTER failed calls in a row.
    """
    checks = check_rows(rows, settings.listing_page_threshold, settings.comparison_phrases)
    prompt_hash, model, sent, failed = content_hash(prompt), settings.judge_model, 0, 0
    for row in rows:
        rid = row_id(row)
        if any(not checks[rid][check][0] for check in _MOOT):
            yield Call("judge", rid, prompt_hash, model, "", {}, 0.0, 0.0, "skipped")
            continue
        state = state_of(row)
        key = (rid, prompt_hash, model, content_hash(state))
        if key in cached:
            yield cached[key]._replace(cache="hit", duration_s=0.0)
            continue
        if limit is not None and sent >= limit:
            continue
        sent += 1
        start = time.monotonic()
        output, cache = _judged(row, ask, prompt_text(prompt, state), page_of(row))
        yield Call("judge", *key[:3], key[3], output, 0.0, time.monotonic() - start, cache)
        failed = failed + 1 if cache == "failed" else 0
        if failed == STOP_AFTER:
            reason = {"stopped": f"{STOP_AFTER} failed calls in a row"}
            yield Call("judge", "", prompt_hash, model, "", reason, 0.0, 0.0, "stopped")
            return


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
    ask: Callable[[str], Reply] | None = None,
    page_of: Callable[[dict], str] | None = None,
    limit: int | None = None,
) -> Path:
    unknown = [step for step in steps if step not in STEPS]
    if unknown:
        raise ValueError(f"unknown step: {', '.join(unknown)}; known steps: {', '.join(STEPS)}")
    run_id = now.strftime("%Y%m%dT%H%M%SZ")
    previous_id = against or store.latest_before(run_id)
    previous = summarise(store.calls(previous_id)) if previous_id else None
    imported_prompt = store.pin("jev_imported", jev_prompt_hash())
    judge = judge_prompt(GUIDE.read_text())
    store.create(
        {
            "run_id": run_id,
            "started_at": now.isoformat(),
            "commit": commit,
            "settings": settings.effective(),
            "input_hash": content_hash(csv_path.read_bytes().decode()),
            "prompts": {
                "jev": jev_prompt_hash(),
                "jev_imported": imported_prompt,
                "judge": content_hash(judge),
            },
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
    if "judge" in steps:
        cached = store.cached("judge")
        each = dict(ask=ask, state_of=state_of, page_of=page_of, cached=cached, limit=limit)
        for call in judge_calls(rows, settings, judge, **each):
            store.append(run_id, [call])
    text = render(run_id, summarise(store.calls(run_id)), previous_id, previous)
    return store.write_report(run_id, text)
