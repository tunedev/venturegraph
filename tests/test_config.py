from venturegraph.config import Settings


def test_effective_config_redacts_the_api_key():
    settings = Settings("sk-or-secret", "meta/muse-ember-1.1:free", "ddgs", 20.0)
    effective = settings.effective()
    assert "sk-or-secret" not in str(effective)
    assert effective["discovery_model"] == "meta/muse-ember-1.1:free"
    assert effective["search_provider"] == "ddgs"
