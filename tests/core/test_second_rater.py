from venturegraph.core.labelling import LIFECYCLES
from venturegraph.core.second_rater import (
    JEV_COLUMNS,
    QUESTIONS,
    agrees,
    audited,
    flag,
    review,
    to_columns,
)

LABELLED = {
    "labelled_by": "human",
    "relationship_type": "implementation",
    "unclassified_reason": "",
    "lifecycle_status": "active",
    "evidence_status": "supported",
    "fi_qualifies": "yes",
    "registry_country": "GB",
}
AGREE = {
    "relationship": ("implementation", 0.97),
    "lifecycle_status": ("active", 0.9),
    "evidence_status": ("supported", 0.95),
    "institution_type": ("yes", 0.99),
}


def _rated(row, answers):
    return row | to_columns(answers)


def test_questions_offer_every_relationship_and_both_unclassified_reasons():
    assert list(QUESTIONS["relationship"]["criteria"]) == [
        "acquisition",
        "investment",
        "implementation",
        "poc",
        "partnership",
        "mention",
        "out_of_taxonomy",
        "insufficient_evidence",
    ]
    assert list(QUESTIONS["lifecycle_status"]["criteria"]) == [*LIFECYCLES, "unknown"]
    assert all(q["type"] == "choice" and q["instructions"] for q in QUESTIONS.values())


def test_answers_become_jev_columns_only():
    columns = to_columns(AGREE)
    assert list(columns) == JEV_COLUMNS
    assert columns["jev_relationship"] == "implementation"
    assert columns["jev_confidence_relationship"] == "0.97"


def test_matching_confident_answers_agree():
    row = _rated(LABELLED, AGREE)
    assert set(review(row, 0.8).values()) == {"agree"}
    assert flag(row, 0.8) == "agree"


def test_a_different_answer_disagrees_and_wins_over_low():
    answers = AGREE | {"relationship": ("poc", 0.9), "evidence_status": ("supported", 0.5)}
    row = _rated(LABELLED, answers)
    assert review(row, 0.8)["relationship"] == "disagree"
    assert review(row, 0.8)["evidence_status"] == "low"
    assert flag(row, 0.8) == "disagree"


def test_a_matching_answer_below_the_threshold_is_low():
    row = _rated(LABELLED, AGREE | {"lifecycle_status": ("active", 0.6)})
    assert flag(row, 0.8) == "low"


def test_an_unclassified_label_compares_its_reason_and_skips_lifecycle():
    human = LABELLED | {
        "relationship_type": "unclassified",
        "unclassified_reason": "out_of_taxonomy",
        "lifecycle_status": "",
    }
    answers = AGREE | {"relationship": ("out_of_taxonomy", 0.9), "lifecycle_status": ("x", 0.1)}
    verdicts = review(_rated(human, answers), 0.8)
    assert verdicts["relationship"] == "agree"
    assert "lifecycle_status" not in verdicts


def test_institution_type_is_compared_only_inside_the_fi_jurisdictions():
    for country in ("", "AU"):
        verdicts = review(_rated(LABELLED | {"registry_country": country}, AGREE), 0.8)
        assert "institution_type" not in verdicts


def test_an_unlabelled_or_unrated_row_has_no_verdict():
    assert review(_rated(LABELLED | {"labelled_by": ""}, AGREE), 0.8) == {}
    assert flag(LABELLED, 0.8) == ""


def test_a_mention_does_not_compare_lifecycle():
    human = LABELLED | {"relationship_type": "mention", "lifecycle_status": "completed"}
    answers = AGREE | {"relationship": ("mention", 0.9), "lifecycle_status": ("unknown", 0.9)}
    assert "lifecycle_status" not in review(_rated(human, answers), 0.8)


EXTRACTED = LABELLED | {"labelled_by": ""}


def test_a_rated_row_agrees_when_jev_matches_every_label_question_confidently():
    assert agrees(_rated(EXTRACTED, AGREE), 0.8)


def test_one_different_answer_breaks_agreement():
    row = _rated(EXTRACTED, AGREE | {"evidence_status": ("insufficient", 0.95)})
    assert not agrees(row, 0.8)


def test_one_low_confidence_answer_breaks_agreement():
    row = _rated(EXTRACTED, AGREE | {"relationship": ("implementation", 0.79)})
    assert not agrees(row, 0.8)


def test_an_unrated_row_does_not_agree():
    assert not agrees(EXTRACTED, 0.8)


def test_audit_pick_depends_only_on_vendor_customer_url():
    rows = [{"vendor": f"V{i}", "customer": "C", "url": "u"} for i in range(400)]
    picked = [r for r in rows if audited(r, 0.25)]
    assert 60 < len(picked) < 140
    assert all(audited(r | {"relationship_type": "poc"}, 0.25) for r in picked)
    assert not any(audited(r, 0.0) for r in rows)
    assert all(audited(r, 1.0) for r in rows)


def test_an_auto_label_is_not_reviewed():
    assert review(_rated(LABELLED | {"labelled_by": "auto"}, AGREE), 0.8) == {}
