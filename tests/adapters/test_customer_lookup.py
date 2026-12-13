import httpx

from venturegraph.adapters.outbound import customer_lookup, gleif, wikidata
from venturegraph.core.registry import RegistryEntity

KINGDOM = RegistryEntity("2138004N9K31CATCK953", "KINGDOM BANK LIMITED", "GB")


def _down(*args, **kwargs):
    raise httpx.ConnectError("down")


def test_wikidata_outage_still_returns_gleif_matches_with_a_warning(monkeypatch):
    monkeypatch.setattr(wikidata, "aliases", _down)
    monkeypatch.setattr(gleif, "records", lambda leis, timeout_s: [])
    monkeypatch.setattr(gleif, "search", lambda names, timeout_s: [KINGDOM])
    findings = customer_lookup.find("Kingdom Bank", timeout_s=1)
    assert findings.entities == [KINGDOM]
    assert findings.warnings == ["Wikidata unavailable: down"]


def test_gleif_outage_returns_no_entities_with_a_warning(monkeypatch):
    monkeypatch.setattr(wikidata, "aliases", lambda name, timeout_s: [])
    monkeypatch.setattr(gleif, "records", _down)
    monkeypatch.setattr(gleif, "search", _down)
    findings = customer_lookup.find("Kingdom Bank", timeout_s=1)
    assert findings.entities == []
    assert findings.warnings == ["GLEIF unavailable: down"]
