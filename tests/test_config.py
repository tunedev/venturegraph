from pathlib import Path

from venturegraph.config import Settings


def test_effective_config_redacts_the_api_key():
    settings = Settings(
        openrouter_api_key="sk-or-secret",
        discovery_model="meta/muse-ember-1.1:free",
        search_provider="ddgs",
        http_timeout_s=1.0,
        cache_dir=Path("unused"),
        max_pages=1,
    )
    effective = settings.effective()
    assert "sk-or-secret" not in str(effective)
    assert effective["discovery_model"] == "meta/muse-ember-1.1:free"
    assert effective["search_provider"] == "ddgs"
