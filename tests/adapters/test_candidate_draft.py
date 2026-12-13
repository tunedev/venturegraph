from datetime import date

from venturegraph.adapters.agents.evidence_discovery import CandidateDraft, DiscoveryBatch

BASE = dict(
    vendor="Halvard Security",
    customer="Northgate Bank",
    customer_country="NO",
    quote="Northgate Bank has rolled out Halvard Shield.",
    event_date=None,
    event_date_precision="unknown",
    is_hard_negative=False,
    negative_kind=None,
)


def test_iso_date_becomes_a_date():
    draft = CandidateDraft(**BASE, published_at="2026-03-01")
    assert draft.to_candidate("https://example.com/story", None).published_at == date(2026, 3, 1)


def test_unparseable_date_becomes_none():
    draft = CandidateDraft(**BASE, published_at="March 2026")
    assert draft.to_candidate("https://example.com/story", None).published_at is None


def test_batch_accepts_drafts_with_null_fields_dropped():
    dumped = {k: v for k, v in BASE.items() if v is not None}
    batch = DiscoveryBatch.model_validate({"candidates": [dumped]})
    assert batch.candidates[0].published_at is None


def test_metadata_date_is_kept_apart_from_the_page_text_date():
    draft = CandidateDraft(**BASE, published_at="2026-03-01")
    candidate = draft.to_candidate("https://example.com/story", date(2020, 1, 1))
    assert candidate.published_at == date(2026, 3, 1)
    assert candidate.metadata_published_at == date(2020, 1, 1)
