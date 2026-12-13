from collections.abc import Callable
from pathlib import Path

from venturegraph.adapters.inbound import evidence_csv
from venturegraph.core.registry import RegistryEntity

Lookup = Callable[[str], list[RegistryEntity]]
Ask = Callable[[str], str]
Say = Callable[[str], None]

REGISTRY_COLUMNS = ["customer_lei", "registry_name", "registry_country"]


_QUIT = object()


def _pick(customer: str, lookup: Lookup, ask: Ask, say: Say) -> RegistryEntity | None | object:
    name = customer
    while True:
        candidates = lookup(name)
        say(f"\nGLEIF matches for {name!r}:")
        for n, entity in enumerate(candidates, 1):
            say(f"  {n}  {entity.name}  ({entity.country})  {entity.lei}")
        reply = ask("number, 0 = no match, /name = search again, q = quit > ").strip()
        if reply == "q":
            return _QUIT
        if reply.startswith("/"):
            name = reply[1:].strip() or customer
        elif reply == "0":
            return None
        elif reply.isdigit() and 1 <= int(reply) <= len(candidates):
            return candidates[int(reply) - 1]


def _apply(row: dict, entity: RegistryEntity | None) -> dict:
    if entity is None:
        return row | {"customer_lei": "none", "registry_name": "", "registry_country": ""}
    return row | {
        "customer_lei": entity.lei,
        "registry_name": entity.name,
        "registry_country": entity.country,
        "customer_country": entity.country,
    }


def match_csv(path: Path, lookup: Lookup, ask: Ask = input, say: Say = print) -> None:
    """Matches each unmatched customer to a GLEIF entity once, saving after each customer."""
    columns, rows = evidence_csv.load(path, REGISTRY_COLUMNS)
    customers = list(dict.fromkeys(r["customer"] for r in rows if not r.get("customer_lei")))
    say(f"{len(customers)} customers to match.")
    for customer in customers:
        sample = next(r for r in rows if r["customer"] == customer)
        say(f"\n{customer}  (vendor {sample['vendor']})\n  quote: {sample['quote']}")
        entity = _pick(customer, lookup, ask, say)
        if entity is _QUIT:
            return
        rows = [_apply(r, entity) if r["customer"] == customer else r for r in rows]
        evidence_csv.save(path, columns, rows)
