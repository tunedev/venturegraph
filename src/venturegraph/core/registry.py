import re
from dataclasses import dataclass, field

_EU = "AT BE BG CY CZ DE DK EE ES FI FR GR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK"
FI_JURISDICTIONS = frozenset(_EU.split()) | {"IS", "LI", "NO", "GB", "CH"}
_LEGAL_SUFFIXES = frozenset(
    "limited ltd plc sa ag inc llc nv bv gmbh spa asa ab as oyj se corp corporation publ".split()
)


@dataclass(frozen=True)
class RegistryEntity:
    lei: str
    name: str
    country: str
    city: str = ""
    category: str = ""
    status: str = ""


@dataclass(frozen=True)
class Alias:
    label: str
    description: str
    leis: tuple[str, ...] = ()


@dataclass(frozen=True)
class Findings:
    aliases: list[Alias]
    entities: list[RegistryEntity]
    warnings: list[str] = field(default_factory=list)


Ranked = list[tuple[RegistryEntity, list[str]]]


def in_fi_jurisdiction(country: str) -> bool:
    """EEA, UK and Switzerland, by ISO 3166-1 alpha-2 code."""
    return country in FI_JURISDICTIONS


def _normalise(name: str) -> str:
    joined = re.sub(r"[./]", "", name.casefold())
    words = re.sub(r"[^\w\s]", " ", joined).split()
    return " ".join(w for w in words if w not in _LEGAL_SUFFIXES)


def _reasons(entity: RegistryEntity, names: set[str], hint: str, linked: set[str]) -> list[str]:
    checks = [
        (entity.lei in linked, "via Wikidata"),
        (_normalise(entity.name) in names, "name match"),
        (bool(hint) and entity.country == hint, "country match"),
        (entity.status not in ("", "ISSUED"), entity.status),
        (entity.category == "BRANCH", "branch"),
    ]
    return [reason for hit, reason in checks if hit]


_GOOD = ("via Wikidata", "name match", "country match")


def _key(pair: tuple[RegistryEntity, list[str]]) -> tuple:
    entity, reasons = pair
    return (
        [reason not in reasons for reason in _GOOD],
        entity.status not in ("", "ISSUED"),
        entity.category == "BRANCH",
    )


def rank(
    entities: list[RegistryEntity], names: list[str], country_hint: str, linked_leis: set[str]
) -> Ranked:
    """Orders candidates: Wikidata link, name match, country match, current, not a branch."""
    wanted = {_normalise(name) for name in names}
    return sorted(((e, _reasons(e, wanted, country_hint, linked_leis)) for e in entities), key=_key)


def tied(ranked: Ranked) -> bool:
    return len(ranked) > 1 and _key(ranked[0]) == _key(ranked[1])


def suggested(ranked: Ranked) -> RegistryEntity | None:
    """The top candidate when it is linked or named, current, and not tied with the next."""
    if not ranked or tied(ranked):
        return None
    entity, reasons = ranked[0]
    if {"via Wikidata", "name match"} & set(reasons) and entity.status in ("", "ISSUED"):
        return entity
    return None
