import httpx

from venturegraph.core.registry import RegistryEntity

_API = "https://api.gleif.org/api/v1"


def parse_completions(body: dict) -> list[str]:
    links = (item.get("relationships", {}).get("lei-records") for item in body["data"])
    return [link["data"]["id"] for link in links if link]


def _entity(record: dict) -> RegistryEntity:
    attributes = record["attributes"]
    entity = attributes["entity"]
    registration = attributes["registration"]["status"]
    return RegistryEntity(
        lei=attributes["lei"],
        name=entity["legalName"]["name"],
        country=entity["legalAddress"]["country"],
        city=entity["legalAddress"]["city"],
        category=entity["category"] or "",
        status=registration if entity["status"] == "ACTIVE" else "INACTIVE",
    )


def parse_records(body: dict) -> list[RegistryEntity]:
    """Entities from an lei-records body, funds dropped."""
    entities = (_entity(record) for record in body["data"])
    return [entity for entity in entities if entity.category != "FUND"]


def _get(client: httpx.Client, path: str, params: dict) -> dict:
    response = client.get(path, params=params)
    response.raise_for_status()
    return response.json()


def _records(client: httpx.Client, leis: list[str]) -> list[RegistryEntity]:
    if not leis:
        return []
    params = {"filter[lei]": ",".join(leis), "page[size]": len(leis)}
    return parse_records(_get(client, "/lei-records", params))


def records(leis: list[str], *, timeout_s: float) -> list[RegistryEntity]:
    with httpx.Client(base_url=_API, timeout=timeout_s) as client:
        return _records(client, leis)


def search(names: list[str], *, timeout_s: float, limit: int = 5) -> list[RegistryEntity]:
    """Per name, GLEIF fuzzy completions then full-text matches; deduplicated by LEI."""
    found: dict[str, RegistryEntity] = {}
    with httpx.Client(base_url=_API, timeout=timeout_s) as client:
        for name in names:
            completions = _get(
                client, "/fuzzycompletions", {"field": "entity.legalName", "q": name}
            )
            fulltext = {"filter[fulltext]": name, "page[size]": limit}
            for entity in _records(client, parse_completions(completions)[:limit]) + parse_records(
                _get(client, "/lei-records", fulltext)
            ):
                found.setdefault(entity.lei, entity)
    return list(found.values())
