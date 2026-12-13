import re
from dataclasses import dataclass

_EU = "AT BE BG CY CZ DE DK EE ES FI FR GR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK"
FI_JURISDICTIONS = frozenset(_EU.split()) | {"IS", "LI", "NO", "GB", "CH"}
_LEGAL_SUFFIXES = frozenset(
    "limited ltd plc sa ag inc llc nv bv gmbh spa asa ab as oyj se corp corporation".split()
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


Ranked = list[tuple[RegistryEntity, list[str]]]


def in_fi_jurisdiction(country: str) -> bool:
    """EEA, UK and Switzerland, by ISO 3166-1 alpha-2 code."""
    return country in FI_JURISDICTIONS


def _normalise(name: str) -> str:
    words = re.sub(r"[^\w\s]", " ", name.casefold()).split()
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


def rank(
    entities: list[RegistryEntity], names: list[str], country_hint: str, linked_leis: set[str]
) -> Ranked:
    """Orders candidates: Wikidata link, name match, country match, current, not a branch."""
    wanted = {_normalise(name) for name in names}
    scored = [(e, _reasons(e, wanted, country_hint, linked_leis)) for e in entities]
    good = ("via Wikidata", "name match", "country match")
    return sorted(
        scored,
        key=lambda pair: (
            [reason not in pair[1] for reason in good],
            pair[0].status not in ("", "ISSUED"),
            pair[0].category == "BRANCH",
        ),
    )


def suggested(ranked: Ranked) -> RegistryEntity | None:
    if ranked and {"via Wikidata", "name match"} & set(ranked[0][1]):
        return ranked[0][0]
    return None
