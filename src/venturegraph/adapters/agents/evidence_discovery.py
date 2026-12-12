from collections.abc import Callable
from datetime import date

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm
from pydantic import BaseModel

from venturegraph.core.evidence import DatePrecision, EvidenceCandidate

INSTRUCTION = """\
You collect public evidence about cybersecurity vendors and European financial institutions.

Find vendor case studies, customer stories and press releases where a cybersecurity vendor
names a customer that is a bank, insurer, payment firm, asset manager or other financial
institution based in the EEA, UK or Switzerland.

Also collect hard negatives, and set is_hard_negative=true with negative_kind set to one of:
acquired_vendor, partnership_without_implementation, us_financial_institution,
outside_window, unnamed_customer, parent_subsidiary, ambiguous_name, many_companies.

Rules:
- Use web_search to find pages, then fetch_page to read each page before citing it.
- quote is 1-2 sentences copied character for character from the fetched page text,
  naming or clearly referring to both companies. Never paraphrase.
- url is the page you fetched the quote from.
- Dates are YYYY-MM-DD. published_at is the page's publication date if shown, else null.
  event_date is when the deployment or deal happened if stated, with event_date_precision;
  otherwise null and unknown.
- Do not judge or label the relationship type, status or ownership. Only collect evidence.
- Skip pages you cannot fetch. Return every candidate you found, including weak ones.

The user's brief narrows what to look for.
"""


class CandidateDraft(BaseModel):
    """The agent's output for one candidate. Dates are ISO strings (YYYY-MM-DD).

    Nullable fields default to None because ADK drops null fields from the structured response.
    """

    vendor: str
    customer: str
    customer_country: str | None = None
    quote: str
    url: str
    published_at: str | None = None
    event_date: str | None = None
    event_date_precision: DatePrecision
    is_hard_negative: bool
    negative_kind: str | None = None

    def to_candidate(self) -> EvidenceCandidate:
        return EvidenceCandidate(
            **self.model_dump(exclude={"published_at", "event_date"}),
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


def build_discovery_agent(model: str, tools: list[Callable]) -> LlmAgent:
    """An agent that proposes evidence candidates. It never assigns labels."""
    return LlmAgent(
        name="evidence_discovery",
        model=LiteLlm(model=f"openrouter/{model}"),
        instruction=INSTRUCTION,
        tools=tools,
        output_schema=DiscoveryBatch,
        output_key="batch",
    )
