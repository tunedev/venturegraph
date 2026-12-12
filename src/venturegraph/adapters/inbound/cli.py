import argparse
from pathlib import Path

from venturegraph.adapters.agents.discovery_run import discover
from venturegraph.config import load_settings


def _discover(args: argparse.Namespace) -> None:
    result = discover(args.brief, load_settings())
    with Path(args.out).open("a") as out:
        for candidate in result.verified:
            out.write(candidate.model_dump_json() + "\n")
    u = result.usage
    print(
        f"candidates={len(result.verified) + len(result.rejected)} "
        f"verified={len(result.verified)} rejected_unverified={len(result.rejected)} "
        f"input_tokens={u.input_tokens} output_tokens={u.output_tokens} cost_usd={u.cost_usd:.4f}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(prog="venturegraph")
    commands = parser.add_subparsers(required=True)
    discover_cmd = commands.add_parser("discover", help="collect evidence candidates")
    discover_cmd.add_argument("--brief", required=True)
    discover_cmd.add_argument("--out", required=True)
    discover_cmd.set_defaults(handler=_discover)
    args = parser.parse_args()
    args.handler(args)
