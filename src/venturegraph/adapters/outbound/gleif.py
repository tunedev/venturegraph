import httpx

from venturegraph.core.registry import RegistryEntity

_API = "https://api.gleif.org/api/v1"


def parse_completions(body: dict) -> list[str]:
    links = (item.get("relationships", {}).get("lei-records") for item in body["data"])
    return [link["data"]["id"] for link in links if link]


def parse_records(body: dict) -> list[RegistryEntity]:
    return [
        RegistryEntity(
            lei=record["attributes"]["lei"],
            name=record["attributes"]["entity"]["legalName"]["name"],
            country=record["attributes"]["entity"]["legalAddress"]["country"],
        )
        for record in body["data"]
    ]


def search(name: str, *, timeout_s: float, limit: int = 5) -> list[RegistryEntity]:
    """GLEIF fuzzy name completions first, then full-text matches, deduplicated by LEI."""
    with httpx.Client(base_url=_API, timeout=timeout_s) as client:

        def get(path: str, params: dict) -> dict:
            response = client.get(path, params=params)
            response.raise_for_status()
            return response.json()

        leis = parse_completions(
            get("/fuzzycompletions", {"field": "entity.legalName", "q": name})
        )[:limit]
        fuzzy = (
            parse_records(get("/lei-records", {"filter[lei]": ",".join(leis), "page[size]": limit}))
            if leis
            else []
        )
        fulltext = parse_records(
            get("/lei-records", {"filter[fulltext]": name, "page[size]": limit})
        )
    seen: dict[str, RegistryEntity] = {}
    for entity in fuzzy + fulltext:
        seen.setdefault(entity.lei, entity)
    return list(seen.values())
