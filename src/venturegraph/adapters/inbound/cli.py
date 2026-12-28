import argparse
import json
import subprocess
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

import httpx

from venturegraph.adapters.agents.discovery_run import discover
from venturegraph.adapters.inbound.cycle_cli import run_cycle
from venturegraph.adapters.inbound.label_cli import label_csv
from venturegraph.adapters.inbound.rate_cli import rate_csv
from venturegraph.adapters.inbound.registry_cli import link_for, match_csv, mentions
from venturegraph.adapters.inbound.triage_cli import triage_csv
from venturegraph.adapters.outbound import acp_judge, customer_lookup, jev_rater, llm_rater
from venturegraph.adapters.outbound.page_cache import PageCache
from venturegraph.adapters.outbound.run_store import FileRunStore
from venturegraph.config import Settings, load_settings
from venturegraph.core.second_rater import (
    JEV_COLUMNS,
    LLM_COLUMNS,
    llm_columns,
    to_columns,
)


def _openrouter(settings: Settings) -> Settings:
    if not settings.openrouter_api_key:
        sys.exit("OPENROUTER_API_KEY is not set in .env or the environment.")
    return settings


def _discover(args: argparse.Namespace) -> None:
    settings = _openrouter(load_settings())
    started_at = datetime.now(UTC).isoformat()
    print(f"config: {json.dumps(settings.effective())}")
    result = discover(args.brief, settings)
    with Path(args.out).open("a") as out:
        for candidate in result.verified:
            out.write(candidate.model_dump_json() + "\n")
    u = result.usage
    totals = {
        "pages_read": result.pages_read,
        "searches": result.searches,
        "candidates": len(result.verified) + len(result.rejected),
        "verified": len(result.verified),
        "rejected_unverified": len(result.rejected),
        "input_tokens": u.input_tokens,
        "output_tokens": u.output_tokens,
        "cost_usd": round(u.cost_usd, 6),
    }
    manifest = {
        "config": settings.effective(),
        "brief": args.brief,
        "started_at": started_at,
        "ended_at": datetime.now(UTC).isoformat(),
        "totals": totals,
    }
    with Path(f"{args.out}.runs.jsonl").open("a") as runs:
        runs.write(json.dumps(manifest) + "\n")
    print(" ".join(f"{k}={v}" for k, v in totals.items()))


def _registry(args: argparse.Namespace) -> None:
    settings = load_settings()
    cache = PageCache(settings.cache_dir, settings.http_timeout_s)
    match_csv(
        args.csv,
        lambda name: customer_lookup.find(name, timeout_s=settings.http_timeout_s),
        rematch=args.rematch,
        context=lambda row: mentions(cache.page(row["url"]).text, row["customer"]),
        site=lambda row: link_for(cache.page(row["url"]).links, row["customer"]),
    )


def _jev(settings: Settings) -> tuple[Callable[[str], dict[str, str]], list[str]]:
    if not settings.typesafe_api_key:
        sys.exit("TYPESAFE_API_KEY is not set in .env or the environment.")

    def ask(text: str) -> dict[str, str]:
        return to_columns(
            jev_rater.rate(
                text,
                api_key=settings.typesafe_api_key,
                model=settings.jev_model,
                timeout_s=settings.http_timeout_s,
            )
        )

    return ask, JEV_COLUMNS


def _llm(settings: Settings) -> tuple[Callable[[str], dict[str, str]], list[str]]:
    _openrouter(settings)

    def ask(text: str) -> dict[str, str]:
        return llm_columns(
            llm_rater.rate(
                text,
                api_key=settings.openrouter_api_key,
                model=settings.rater_model,
                timeout_s=settings.http_timeout_s,
            )
        )

    return ask, LLM_COLUMNS


def _rate(args: argparse.Namespace) -> None:
    settings = load_settings()
    ask, columns = {"jev": _jev, "llm": _llm}[args.rater](settings)
    cache = PageCache(settings.cache_dir, settings.http_timeout_s)
    print(f"config: {json.dumps(settings.effective())}")

    def rate(row: dict) -> dict[str, str]:
        return ask(jev_rater.state(row, cache.page(row["url"]).text))

    try:
        rate_csv(args.csv, rate, columns, again=args.again)
    except httpx.HTTPStatusError as error:
        sys.exit(
            f"The {args.rater} rater refused a row ({error.response.status_code}): "
            f"{error.response.text}. Rows rated so far are saved; run rate again to carry on."
        )
    except httpx.HTTPError as error:
        sys.exit(f"The {args.rater} rater is unreachable: {error}. Rows rated so far are saved.")


def _triage(args: argparse.Namespace) -> None:
    settings = load_settings()
    print(f"config: {json.dumps(settings.effective())}")
    triage_csv(args.csv, settings.review_threshold, settings.audit_share)


def _cycle(args: argparse.Namespace) -> None:
    settings = load_settings()
    cache = PageCache(settings.cache_dir, settings.http_timeout_s)
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True
    ).stdout.strip()
    try:
        report = run_cycle(
            args.csv,
            FileRunStore(settings.runs_dir),
            settings,
            steps=args.steps.split(","),
            against=args.against,
            state_of=lambda row: jev_rater.state(row, cache.page(row["url"]).text),
            commit=commit,
            now=datetime.now(UTC),
            ask=partial(
                acp_judge.ask,
                command=settings.acp_command,
                model=settings.judge_model,
                timeout_s=settings.judge_timeout_s,
            ),
            page_of=lambda row: cache.page(row["url"]).text,
            limit=args.limit,
        )
    except (ValueError, FileNotFoundError) as error:
        sys.exit(str(error))
    print(report)


def main() -> None:
    parser = argparse.ArgumentParser(prog="venturegraph")
    commands = parser.add_subparsers(required=True)
    discover_cmd = commands.add_parser("discover", help="collect evidence candidates")
    discover_cmd.add_argument("--brief", required=True)
    discover_cmd.add_argument("--out", required=True)
    discover_cmd.set_defaults(handler=_discover)
    label_cmd = commands.add_parser("label", help="label evidence rows with the guide's rules")
    label_cmd.add_argument("--csv", required=True, type=Path)
    label_cmd.set_defaults(
        handler=lambda args: label_csv(args.csv, threshold=load_settings().review_threshold)
    )
    registry_cmd = commands.add_parser("registry", help="match customers to GLEIF entities")
    registry_cmd.add_argument("--csv", required=True, type=Path)
    registry_cmd.add_argument("--rematch", default="", help="customer name to match again")
    registry_cmd.set_defaults(handler=_registry)
    rate_cmd = commands.add_parser("rate", help="ask Jev the label questions for each row")
    rate_cmd.add_argument("--csv", required=True, type=Path)
    rate_cmd.add_argument("--again", action="store_true", help="rate rated rows again")
    rate_cmd.add_argument(
        "--rater", choices=["jev", "llm"], default="jev", help="which rater fills its columns"
    )
    rate_cmd.set_defaults(handler=_rate)
    triage_cmd = commands.add_parser(
        "triage", help="mark rows the extractor and Jev agree on as auto-labelled"
    )
    triage_cmd.add_argument("--csv", required=True, type=Path)
    triage_cmd.set_defaults(handler=_triage)
    cycle_cmd = commands.add_parser(
        "cycle", help="log rule checks, labels and judgements into a run and report on it"
    )
    cycle_cmd.add_argument("--csv", required=True, type=Path)
    cycle_cmd.add_argument("--against", default=None, help="run id to compare with")
    cycle_cmd.add_argument("--steps", default="rules,label", help="comma-separated steps")
    cycle_cmd.add_argument("--limit", type=int, default=None, help="most new judge calls")
    cycle_cmd.set_defaults(handler=_cycle)
    args = parser.parse_args()
    try:
        args.handler(args)
    except (KeyboardInterrupt, EOFError):
        print("\nStopped. Anything already saved is kept.", file=sys.stderr)
        sys.exit(130)
