from venturegraph.adapters.outbound import gleif, wikidata
from venturegraph.core.registry import Findings, RegistryEntity


def find(name: str, *, timeout_s: float, max_aliases: int = 3) -> Findings:
    """Wikidata aliases for the name, then GLEIF entities linked by LEI or found by any name."""
    aliases = wikidata.aliases(name, timeout_s=timeout_s)[:max_aliases]
    linked = [lei for alias in aliases for lei in alias.leis]
    names = list(dict.fromkeys([name, *(alias.label for alias in aliases)]))
    found = gleif.records(linked, timeout_s=timeout_s) + gleif.search(names, timeout_s=timeout_s)
    entities: dict[str, RegistryEntity] = {}
    for entity in found:
        entities.setdefault(entity.lei, entity)
    return Findings(aliases, list(entities.values()))
