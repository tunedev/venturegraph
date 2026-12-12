from venturegraph.adapters.inbound.label_cli import label_row

ROW = {
    "vendor": "Halvard Security",
    "customer": "Fjordbank",
    "customer_country": "NO",
    "quote": "Fjordbank has gone live with Halvard, selected through a tender last spring.",
    "url": "https://example.com/story",
    "published_at": "",
    "metadata_published_at": "2026-04-24",
}


def _scripted(*answers):
    replies = iter(answers)
    return lambda prompt: next(replies)


def test_walks_the_guide_to_a_valid_implementation_label():
    ask = _scripted(
        "n",  # control
        "n",  # equity
        "y",  # uses or plans to deploy -> implementation
        "2",  # lifecycle: active
        "1",  # evidence: supported
        "y",  # fi_qualifies
        "",  # keep country NO
        "m",  # published_at from metadata
    )
    labelled = label_row(ROW, ask, say=lambda text: None)
    assert labelled["relationship_type"] == "implementation"
    assert labelled["lifecycle_status"] == "active"
    assert labelled["evidence_status"] == "supported"
    assert labelled["fi_qualifies"] == "yes"
    assert labelled["customer_country"] == "NO"
    assert labelled["published_at"] == "2026-04-24"
    assert labelled["labelled_by"] == "human"


def test_unnamed_customer_skips_lifecycle_and_fixes_evidence():
    ask = _scripted("n", "n", "n", "n", "n", "n", "n", "u", "", "")
    labelled = label_row(ROW, ask, say=lambda text: None)
    assert labelled["relationship_type"] == "unclassified"
    assert labelled["unclassified_reason"] == "insufficient_evidence"
    assert labelled["lifecycle_status"] == ""
    assert labelled["evidence_status"] == "insufficient"
