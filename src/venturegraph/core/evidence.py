import re
from datetime import date
from typing import Literal

from pydantic import BaseModel

DatePrecision = Literal["day", "month", "quarter", "year", "unknown"]

_CHAR_MAP = str.maketrans(
    {
        "‘": "'",
        "’": "'",
        "“": '"',
        "”": '"',
        "‐": "-",
        "‑": "-",
        "‒": "-",
        "–": "-",
        "—": "-",
    }
)


class EvidenceCandidate(BaseModel):
    """A sourced snippet naming a vendor and a customer. Carries no labels."""

    vendor: str
    customer: str
    customer_country: str | None
    quote: str
    url: str
    published_at: date | None
    metadata_published_at: date | None
    event_date: date | None
    event_date_precision: DatePrecision
    is_hard_negative: bool
    negative_kind: str | None


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(_CHAR_MAP)).strip().casefold()


def quote_is_verbatim(quote: str, page_text: str) -> bool:
    """True when the quote appears in the page, ignoring whitespace, case and quote/dash style."""
    needle = _normalise(quote)
    return bool(needle) and needle in _normalise(page_text)
