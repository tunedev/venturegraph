import re
from collections.abc import Callable
from pathlib import Path

from venturegraph.adapters.inbound import evidence_csv
from venturegraph.core.registry import (
    Findings,
    Ranked,
    RegistryEntity,
    rank,
    same_site,
    suggested,
    tied,
)

Lookup = Callable[[str], Findings]
Context = Callable[[dict], list[str]]
Site = Callable[[dict], str]
Ask = Callable[[str], str]
Say = Callable[[str], None]

REGISTRY_COLUMNS = ["customer_lei", "registry_name", "registry_country", "customer_site"]
_SHOWN = 10
_QUIT = object()


def _named(name: str) -> re.Pattern:
    return re.compile(rf"(?<!\w){re.escape(name)}(?!\w)", re.IGNORECASE)


def mentions(text: str, name: str, limit: int = 3) -> list[str]:
    """Sentences of the text that name the customer as a whole word, case ignored."""
    named = _named(name)
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [s.strip() for s in sentences if named.search(s)][:limit]


def link_for(links: tuple[tuple[str, str], ...], name: str) -> str:
    """The first link whose anchor text names the customer as a whole word, or ""."""
    named = _named(name)
    return next((url for text, url in links if named.search(text)), "")


def _no_context(row: dict) -> list[str]:
    return []


def _no_site(row: dict) -> str:
    return ""


def _show_row(row: dict, context: Context, site: str, say: Say) -> None:
    say(f"\n{row['customer']}  (vendor {row['vendor']})")
    say(f"  url:   {row['url']}")
    say(f"  quote: {row['quote']}")
    for sentence in context(row):
        say(f"  page:  {sentence}")
    say(f"  site:  {site or 'none - the article does not link this customer'}")
    say(f"  extracted country: {row['customer_country'] or '-'}")


def _show_findings(name: str, findings: Findings, ranked: Ranked, say: Say) -> None:
    for warning in findings.warnings:
        say(f"  warning: {warning}")
    for alias in findings.aliases:
        lei = f"  LEI {', '.join(alias.leis)}" if alias.leis else ""
        say(f"  wikidata: {alias.label} - {alias.description}{lei}")
    say(f"GLEIF matches for {name!r}:")
    top = suggested(ranked)
    for n, (entity, reasons) in enumerate(ranked[:_SHOWN], 1):
        mark = "*" if entity == top else " "
        place = f"{entity.city}, {entity.country}" if entity.city else entity.country
        why = f"  ({', '.join(reasons)})" if reasons else ""
        say(f"  {n:>2}{mark} {entity.name}  {place}  {entity.category} {entity.status}{why}")
    if tied(ranked):
        say("  1 and 2 are tied on every reason: choose by number.")


def _on_site(findings: Findings, link: str) -> set[str]:
    on_site = (a for a in findings.aliases if any(same_site(link, s) for s in a.sites))
    return {lei for alias in on_site for lei in alias.leis}


def _pick(
    row: dict, link: str, lookup: Lookup, ask: Ask, say: Say
) -> RegistryEntity | None | object:
    customer = row["customer"]
    name, searched = customer, None
    while True:
        if name != searched:
            findings = lookup(name)
            names = [customer, name, *(alias.label for alias in findings.aliases)]
            linked = {lei for alias in findings.aliases for lei in alias.leis}
            on_site = _on_site(findings, link)
            hint = row["customer_country"]
            ranked = rank(findings.entities, names, hint, linked, on_site)[:_SHOWN]
            top = suggested(ranked)
            _show_findings(name, findings, ranked, say)
            searched = name
        enter = "Enter = * suggested, " if top else ""
        reply = ask(f"{enter}number, 0 = no match, /name = search again, q = quit > ").strip()
        if reply == "q":
            return _QUIT
        if reply == "" and top:
            return top
        if reply.startswith("/"):
            name = reply[1:].strip() or customer
        elif reply == "0":
            return None
        elif reply.isdigit() and 1 <= int(reply) <= len(ranked):
            return ranked[int(reply) - 1][0]


def _apply(row: dict, entity: RegistryEntity | None, site: str, say: Say) -> dict:
    row = row | {"customer_site": site}
    if entity is None:
        return row | {"customer_lei": "none", "registry_name": "", "registry_country": ""}
    matched = row | {
        "customer_lei": entity.lei,
        "registry_name": entity.name,
        "registry_country": entity.country,
        "customer_country": entity.country,
    }
    if row.get("labelled_by") and row["customer_country"] != entity.country:
        say(
            f"  {row['customer']}: country {row['customer_country'] or '-'} -> "
            f"{entity.country}; this row goes back to todo, relabel it."
        )
        matched["labelled_by"] = ""
    return matched


def match_csv(
    path: Path,
    lookup: Lookup,
    ask: Ask = input,
    say: Say = print,
    rematch: str = "",
    context: Context = _no_context,
    site: Site = _no_site,
) -> None:
    """Matches each unmatched customer, or only `rematch`, to a GLEIF entity once.

    Records the site the article links for the customer. A labelled row whose country changes
    goes back to todo. Saves after each customer.
    """
    _, rows = evidence_csv.load(path, REGISTRY_COLUMNS)
    pending = (r["customer"] for r in rows if rematch == r["customer"] or not r.get("customer_lei"))
    customers = [rematch] if rematch else list(dict.fromkeys(pending))
    say(f"{len(customers)} customers to match.")
    for customer in customers:
        sample = next(r for r in rows if r["customer"] == customer)
        linked = site(sample)
        _show_row(sample, context, linked, say)
        entity = _pick(sample, linked, lookup, ask, say)
        if entity is _QUIT:
            return
        changes = {
            i: evidence_csv.changed(r, _apply(r, entity, linked, say))
            for i, r in enumerate(rows)
            if r["customer"] == customer
        }
        rows = evidence_csv.update(path, changes, REGISTRY_COLUMNS)
