from dataclasses import dataclass

_EU = "AT BE BG CY CZ DE DK EE ES FI FR GR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK"
FI_JURISDICTIONS = frozenset(_EU.split()) | {"IS", "LI", "NO", "GB", "CH"}


@dataclass(frozen=True)
class RegistryEntity:
    lei: str
    name: str
    country: str


def in_fi_jurisdiction(country: str) -> bool:
    """EEA, UK and Switzerland, by ISO 3166-1 alpha-2 code."""
    return country in FI_JURISDICTIONS
