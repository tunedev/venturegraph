from venturegraph.core.evidence import EvidenceCandidate, quote_is_verbatim

PAGE = """Halvard Security announced today that Northgate Bank
has   rolled out the “Halvard Shield” platform across its
retail division — covering 2,000 branches."""


def test_quote_verified_when_present_ignoring_whitespace():
    quote = (
        'Northgate Bank has rolled out the "Halvard Shield" platform'
        " across its retail division - covering 2,000 branches."
    )
    assert quote_is_verbatim(quote, PAGE)


def test_fabricated_quote_rejected():
    paraphrase = "Northgate Bank deployed Halvard Shield in all of its retail branches."
    assert not quote_is_verbatim(paraphrase, PAGE)


def test_empty_quote_rejected():
    assert not quote_is_verbatim("  ", PAGE)


def test_candidate_has_no_label_fields():
    label_fields = {
        "relationship_type",
        "lifecycle_status",
        "evidence_status",
        "ownership_status",
        "fi_qualifies",
    }
    assert label_fields.isdisjoint(EvidenceCandidate.model_fields)
