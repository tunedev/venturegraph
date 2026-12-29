from pathlib import Path

from venturegraph import config
from venturegraph.config import Settings


def test_effective_config_redacts_the_api_keys():
    settings = Settings(
        openrouter_api_key="sk-or-secret",
        discovery_model="meta/muse-ember-1.1:free",
        search_provider="ddgs",
        http_timeout_s=1.0,
        cache_dir=Path("unused"),
        max_pages=1,
        max_searches=1,
        typesafe_api_key="ts-secret",
        jev_model="jev-1.14.0",
        review_threshold=0.8,
        audit_share=0.25,
        rater_model="meta/muse-ember-1.1",
        runs_dir=Path("runs"),
        listing_page_threshold=5,
        comparison_phrases=["like"],
        acp_command=["npx"],
        judge_model="opus",
        judge_timeout_s=1.0,
    )
    effective = settings.effective()
    assert "sk-or-secret" not in str(effective)
    assert "ts-secret" not in str(effective)
    assert effective["jev_model"] == "jev-1.14.0"
    assert effective["discovery_model"] == "meta/muse-ember-1.1:free"
    assert effective["search_provider"] == "ddgs"


def test_settings_load_without_any_api_key(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda: None)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    settings = config.load_settings()
    assert settings.openrouter_api_key == ""
    assert settings.typesafe_api_key == ""
