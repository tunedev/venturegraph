import httpx

from venturegraph.adapters.outbound import gleif, wikidata
from venturegraph.core.registry import Findings, RegistryEntity


def find(name: str, *, timeout_s: float, max_aliases: int = 3) -> Findings:
    """Wikidata aliases for the name, then GLEIF entities linked by LEI or found by any name.

    A source that fails contributes nothing and a warning.
    """
    warnings = []
    try:
        aliases = wikidata.aliases(name, timeout_s=timeout_s)[:max_aliases]
    except httpx.HTTPError as error:
        aliases = []
        warnings.append(f"Wikidata unavailable: {error}")
    linked = [lei for alias in aliases for lei in alias.leis]
    names = list(dict.fromkeys([name, *(alias.label for alias in aliases)]))
    try:
        linked_found = gleif.records(linked, timeout_s=timeout_s)
        found = linked_found + gleif.search(names, timeout_s=timeout_s)
    except httpx.HTTPError as error:
        found = []
        warnings.append(f"GLEIF unavailable: {error}")
    else:
        held = {entity.lei for entity in linked_found}
        warnings += [
            f"Wikidata links LEI {lei}, which GLEIF lists as a fund or does not hold"
            for lei in linked
            if lei not in held
        ]
    entities: dict[str, RegistryEntity] = {}
    for entity in found:
        entities.setdefault(entity.lei, entity)
    return Findings(aliases, list(entities.values()), warnings)
