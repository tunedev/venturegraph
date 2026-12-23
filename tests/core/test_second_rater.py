from venturegraph.core.labelling import LIFECYCLES
from venturegraph.core.second_rater import (
    JEV_COLUMNS,
    QUESTIONS,
    agrees,
    audited,
    flag,
    llm_columns,
    machine_label,
    review,
    to_columns,
    triage,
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


UNLABELLED = {
    "vendor": "V",
    "customer": "C",
    "url": "u",
    "labelled_by": "",
    "relationship_type": "",
    "unclassified_reason": "",
    "lifecycle_status": "",
    "evidence_status": "",
    "fi_qualifies": "",
    "customer_country": "GB",
    "registry_country": "",
}


def _both(answers, llm=None):
    llm = llm or {q: choice for q, (choice, _) in answers.items()}
    return UNLABELLED | to_columns(answers) | llm_columns(llm)


def test_a_row_agrees_when_both_raters_give_every_answer_and_jev_is_confident():
    assert agrees(_both(AGREE), 0.8)


def test_one_different_answer_breaks_agreement():
    llm = {q: choice for q, (choice, _) in AGREE.items()} | {"evidence_status": "insufficient"}
    assert not agrees(_both(AGREE, llm), 0.8)


def test_one_low_confidence_answer_breaks_agreement():
    assert not agrees(_both(AGREE | {"relationship": ("implementation", 0.79)}), 0.8)


def test_a_row_missing_either_rating_does_not_agree():
    assert not agrees(UNLABELLED | to_columns(AGREE), 0.8)
    assert not agrees(_both(AGREE) | {"jev_relationship": ""}, 0.8)


def test_the_auto_label_is_the_agreed_answers():
    assert machine_label(_both(AGREE)) == {
        "relationship_type": "implementation",
        "unclassified_reason": "",
        "lifecycle_status": "active",
        "evidence_status": "supported",
        "fi_qualifies": "yes",
    }


def test_an_unclassified_answer_becomes_a_reason_without_lifecycle():
    answers = AGREE | {"relationship": ("insufficient_evidence", 0.9)}
    label = machine_label(_both(answers | {"evidence_status": ("insufficient", 0.9)}))
    assert label["relationship_type"] == "unclassified"
    assert label["unclassified_reason"] == "insufficient_evidence"
    assert label["lifecycle_status"] == ""


def test_fi_follows_the_registry_country_then_the_customer_country():
    row = _both(AGREE)
    assert machine_label(row | {"registry_country": "US"})["fi_qualifies"] == "no"
    assert machine_label(row | {"customer_country": "US"})["fi_qualifies"] == "no"
    assert machine_label(row | {"customer_country": ""})["fi_qualifies"] == "unknown"


def test_triage_sends_an_agreed_but_invalid_label_to_the_human():
    mention_active = _both(AGREE | {"relationship": ("mention", 0.9)})
    assert triage(mention_active, 0.8, 0.0) == "human"
    assert triage(_both(AGREE), 0.8, 0.0) == "auto"
    assert triage(_both(AGREE), 0.8, 1.0) == "audit"


def test_audit_pick_depends_only_on_vendor_customer_url():
    rows = [{"vendor": f"V{i}", "customer": "C", "url": "u"} for i in range(400)]
    picked = [r for r in rows if audited(r, 0.25)]
    assert 60 < len(picked) < 140
    assert all(audited(r | {"relationship_type": "poc"}, 0.25) for r in picked)
    assert not any(audited(r, 0.0) for r in rows)
    assert all(audited(r, 1.0) for r in rows)


def test_an_auto_label_is_not_reviewed():
    assert review(_rated(LABELLED | {"labelled_by": "auto"}, AGREE), 0.8) == {}
