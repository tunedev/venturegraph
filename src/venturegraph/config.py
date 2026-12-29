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
    max_searches: int
    typesafe_api_key: str
    jev_model: str
    review_threshold: float
    audit_share: float
    rater_model: str
    runs_dir: Path
    listing_page_threshold: int
    comparison_phrases: list[str]
    acp_command: list[str]
    judge_model: str
    judge_timeout_s: float

    def effective(self) -> dict:
        """The resolved settings with secrets redacted, JSON-ready."""
        secrets = {
            "openrouter_api_key": "***" if self.openrouter_api_key else "",
            "typesafe_api_key": "***" if self.typesafe_api_key else "",
        }
        return (
            asdict(self)
            | secrets
            | {"cache_dir": str(self.cache_dir), "runs_dir": str(self.runs_dir)}
        )


def load_settings() -> Settings:
    """Reads settings from .env and the environment; a missing API key reads as empty."""
    load_dotenv()
    return Settings(
        openrouter_api_key=os.environ.get("OPENROUTER_API_KEY", ""),
        discovery_model=os.environ.get("VG_DISCOVERY_MODEL", "meta/muse-ember-1.1:free"),
        search_provider=os.environ.get("VG_SEARCH_PROVIDER", "ddgs"),
        http_timeout_s=float(os.environ.get("VG_HTTP_TIMEOUT_S", "20")),
        cache_dir=Path(os.environ.get("VG_CACHE_DIR", "data/cache/pages")),
        max_pages=int(os.environ.get("VG_MAX_PAGES", "10")),
        max_searches=int(os.environ.get("VG_MAX_SEARCHES", "6")),
        typesafe_api_key=os.environ.get("TYPESAFE_API_KEY", ""),
        jev_model=os.environ.get("VG_JEV_MODEL", "jev-1.14.0"),
        review_threshold=float(os.environ.get("VG_REVIEW_THRESHOLD", "0.8")),
        audit_share=float(os.environ.get("VG_AUDIT_SHARE", "0.25")),
        rater_model=os.environ.get("VG_RATER_MODEL", "meta/muse-ember-1.1"),
        runs_dir=Path(os.environ.get("VG_RUNS_DIR", "runs")),
        listing_page_threshold=int(os.environ.get("VG_LISTING_PAGE_THRESHOLD", "5")),
        comparison_phrases=os.environ.get(
            "VG_COMPARISON_PHRASES", "like,similar to,just as,in the same way as,as ... did"
        ).split(","),
        acp_command=os.environ.get(
            "VG_ACP_COMMAND", "npx -y @agentclientprotocol/claude-agent-acp@0.120.1"
        ).split(),
        judge_model=os.environ.get("VG_JUDGE_MODEL", "opus"),
        judge_timeout_s=float(os.environ.get("VG_JUDGE_TIMEOUT_S", "300")),
    )
