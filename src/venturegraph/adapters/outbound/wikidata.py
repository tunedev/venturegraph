import re

import httpx

from venturegraph.core.registry import Alias

_API = "https://www.wikidata.org/w/api.php"
_HEADERS = {"User-Agent": "venturegraph/0.1 (https://github.com/tunedev/venturegraph)"}
_KINDS = re.compile(
    r"bank|financ|insur|payment|invest|credit|asset|exchange|lender|building society|"
    r"company|corporation|conglomerate",
    re.IGNORECASE,
)
_LEI = "P1278"
_WEBSITE = "P856"


def _values(entity: dict, prop: str) -> tuple[str, ...]:
    claims = entity.get("claims", {}).get(prop, [])
    return tuple(
        c["mainsnak"]["datavalue"]["value"] for c in claims if "datavalue" in c["mainsnak"]
    )


def parse_search(body: dict) -> list[str]:
    return [hit["id"] for hit in body["search"]]


def _alias(entity: dict) -> Alias:
    return Alias(
        label=entity.get("labels", {}).get("en", {}).get("value", ""),
        description=entity.get("descriptions", {}).get("en", {}).get("value", ""),
        leis=_values(entity, _LEI),
        sites=_values(entity, _WEBSITE),
    )


def parse_entities(body: dict, ids: list[str]) -> list[Alias]:
    """Aliases in search order, kept when the description names a financial or corporate kind."""
    aliases = (_alias(body["entities"][i]) for i in ids)
    return [alias for alias in aliases if _KINDS.search(alias.description)]


def aliases(name: str, *, timeout_s: float, limit: int = 5) -> list[Alias]:
    with httpx.Client(timeout=timeout_s, headers=_HEADERS) as client:

        def get(params: dict) -> dict:
            response = client.get(_API, params=params | {"format": "json"})
            response.raise_for_status()
            return response.json()

        search = {"action": "wbsearchentities", "search": name, "language": "en", "limit": limit}
        ids = parse_search(get(search))
        if not ids:
            return []
        props = {"ids": "|".join(ids), "props": "labels|descriptions|claims", "languages": "en"}
        return parse_entities(get({"action": "wbgetentities"} | props), ids)
