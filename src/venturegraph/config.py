import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    openrouter_api_key: str
    discovery_model: str
    http_timeout_s: float


def load_settings() -> Settings:
    """Reads settings from .env and the environment. Fails when the API key is missing."""
    load_dotenv()
    return Settings(
        openrouter_api_key=os.environ["OPENROUTER_API_KEY"],
        discovery_model=os.environ.get("VG_DISCOVERY_MODEL", "deepseek/deepseek-v4-flash-0731"),
        http_timeout_s=float(os.environ.get("VG_HTTP_TIMEOUT_S", "20")),
    )
