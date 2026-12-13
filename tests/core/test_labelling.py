from venturegraph.core.labelling import (
    Label,
    allowed_lifecycles,
    cue_tips,
    decide,
    evidence_options,
    validate,
)


def test_decision_order_stops_at_first_yes():
    assert decide([False, False, True]) == ("implementation", None)


def test_choosing_only_is_out_of_taxonomy():
    assert decide([False, False, False, False, False, True]) == ("unclassified", "out_of_taxonomy")


def test_all_no_is_insufficient_evidence():
    assert decide([False] * 7) == ("unclassified", "insufficient_evidence")


def test_lifecycle_options_follow_the_matrix():
    assert allowed_lifecycles("investment") == ["planned", "completed", "cancelled", "unknown"]
    assert allowed_lifecycles("mention") == ["completed", "unknown"]
    assert allowed_lifecycles("unclassified") == []


def test_evidence_options_follow_the_unclassified_rules():
    assert evidence_options("unclassified", "insufficient_evidence") == ["insufficient"]
    assert evidence_options("unclassified", "out_of_taxonomy") == ["supported"]


GOOD = Label("implementation", None, "active", "supported", "yes", "GB")


def test_valid_label_has_no_problems():
    assert validate(GOOD) == []


def test_forbidden_combinations_are_flagged():
    assert validate(GOOD._replace(relationship_type="mention"))
    assert validate(Label("unclassified", "out_of_taxonomy", "active", "supported", "yes", "GB"))
    assert validate(Label("unclassified", "insufficient_evidence", None, "supported", "no", "US"))
    assert validate(GOOD._replace(customer_country="United Kingdom"))
    assert validate(GOOD._replace(fi_qualifies="maybe"))


def test_tender_quote_gets_the_procurement_tip():
    tips = cue_tips("Northgate Bank selected Halvard through a public tender.")
    assert any("out_of_taxonomy" in tip for tip in tips)


def test_unnamed_customer_quote_gets_the_insufficient_evidence_tip():
    tips = cue_tips("One of the largest European banks uses Halvard.")
    assert any("insufficient_evidence" in tip for tip in tips)
