import os
from dataclasses import asdict, dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    openrouter_api_key: str
    discovery_model: str
    search_provider: str
    http_timeout_s: float
    cache_dir: Path
    max_pages: int

    def effective(self) -> dict:
        """The resolved settings with secrets redacted, JSON-ready."""
        return asdict(self) | {"openrouter_api_key": "***", "cache_dir": str(self.cache_dir)}


def load_settings() -> Settings:
    """Reads settings from .env and the environment. Fails when the API key is missing."""
    load_dotenv()
    return Settings(
        openrouter_api_key=os.environ["OPENROUTER_API_KEY"],
        discovery_model=os.environ.get("VG_DISCOVERY_MODEL", "meta/muse-ember-1.1:free"),
        search_provider=os.environ.get("VG_SEARCH_PROVIDER", "ddgs"),
        http_timeout_s=float(os.environ.get("VG_HTTP_TIMEOUT_S", "20")),
        cache_dir=Path(os.environ.get("VG_CACHE_DIR", "data/cache/pages")),
        max_pages=int(os.environ.get("VG_MAX_PAGES", "10")),
    )
