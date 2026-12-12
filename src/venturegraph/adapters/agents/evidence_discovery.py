from collections.abc import Callable
from datetime import date

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm
from pydantic import BaseModel

from venturegraph.core.evidence import DatePrecision, EvidenceCandidate

SCOUT_INSTRUCTION = """\
You find web pages worth reading for evidence about cybersecurity vendors and European
financial institutions.

Look for vendor case studies, customer stories and press releases where a cybersecurity
vendor names a customer that is a bank, insurer, payment firm, asset manager or other
financial institution based in the EEA, UK or Switzerland. Also look for hard negatives:
acquired vendors, partnerships without an implementation, US financial institutions,
deployments more than a year old, unnamed customers, parent/subsidiary pairs.

Use web_search with several different queries. Return the URLs of the most promising pages,
best first. Return only URLs that web_search gave you. The user's brief narrows the search.
"""

EXTRACTOR_INSTRUCTION = """\
You extract evidence from one web page. The message holds the page URL and its text.

Return one candidate per pair of a cybersecurity vendor and a customer company the page
names or clearly refers to, including weak or negative ones. Return none if there are none.

- quote is 1-2 sentences copied character for character from the page text, naming or
  clearly referring to both companies. Never paraphrase.
- customer_country is the customer's ISO 3166-1 alpha-2 code (GB, DE, IT) if the page
  states or clearly implies it.
- Dates are YYYY-MM-DD. published_at is the publication date shown in the page text, else null.
  event_date is when the deployment or deal happened if stated, with event_date_precision;
  otherwise null and unknown.
- Set is_hard_negative=true with negative_kind one of: acquired_vendor,
  partnership_without_implementation, us_financial_institution, outside_window,
  unnamed_customer, parent_subsidiary, ambiguous_name, many_companies.
- Do not judge or label the relationship type, status or ownership.
"""


class UrlShortlist(BaseModel):
    urls: list[str]


class CandidateDraft(BaseModel):
    """The agent's output for one candidate. Dates are ISO strings (YYYY-MM-DD).

    Nullable fields default to None because ADK drops null fields from the structured response.
    """

    vendor: str
    customer: str
    customer_country: str | None = None
    quote: str
    published_at: str | None = None
    event_date: str | None = None
    event_date_precision: DatePrecision
    is_hard_negative: bool
    negative_kind: str | None = None

    def to_candidate(self, url: str, metadata_published_at: date | None) -> EvidenceCandidate:
        return EvidenceCandidate(
            **self.model_dump(exclude={"published_at", "event_date"}),
            url=url,
            metadata_published_at=metadata_published_at,
            published_at=_iso_date(self.published_at),
            event_date=_iso_date(self.event_date),
        )


def _iso_date(text: str | None) -> date | None:
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


class DiscoveryBatch(BaseModel):
    candidates: list[CandidateDraft]


def build_scout_agent(model: str, tools: list[Callable]) -> LlmAgent:
    """An agent that searches and shortlists page URLs. It never reads pages."""
    return LlmAgent(
        name="url_scout",
        model=LiteLlm(model=f"openrouter/{model}"),
        instruction=SCOUT_INSTRUCTION,
        tools=tools,
        output_schema=UrlShortlist,
        output_key="result",
    )


def build_extractor_agent(model: str) -> LlmAgent:
    """A single-turn agent that proposes candidates from one page. It never assigns labels."""
    return LlmAgent(
        name="evidence_extractor",
        model=LiteLlm(model=f"openrouter/{model}"),
        instruction=EXTRACTOR_INSTRUCTION,
        output_schema=DiscoveryBatch,
        output_key="result",
    )
