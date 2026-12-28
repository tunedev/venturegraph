import json

import pytest

from venturegraph.core.judging import check_evidence, judge_prompt, parse
from venturegraph.core.second_rater import QUESTIONS

PAGE = "Temenos said on Monday. ING went live on Temenos core banking in May. ING is a bank."


def answers(**choices):
    base = {
        "relationship": "implementation",
        "lifecycle_status": "active",
        "evidence_status": "supported",
        "institution_type": "yes",
    }
    sentence = "ING went live on Temenos core banking in May."
    return {
        q: {"choice": c, "evidence": sentence, "reason": "r"} for q, c in (base | choices).items()
    }


def test_prompt_lists_every_option_and_the_guide():
    prompt = judge_prompt("GUIDE TEXT")
    assert "GUIDE TEXT" in prompt
    assert all(option in prompt for spec in QUESTIONS.values() for option in spec["criteria"])


def test_fenced_reply_parses():
    reply = "```json\n" + json.dumps(answers()) + "\n```"
    assert parse(reply)["relationship"]["choice"] == "implementation"


def test_prose_before_json_parses():
    assert parse("Here you go:\n" + json.dumps(answers()))["institution_type"]["choice"] == "yes"


def test_missing_question_is_refused():
    reply = answers()
    del reply["lifecycle_status"]
    with pytest.raises(ValueError, match="lifecycle_status"):
        parse(json.dumps(reply))


def test_unknown_option_is_refused():
    with pytest.raises(ValueError, match="relationship"):
        parse(json.dumps(answers(relationship="vendor")))


def test_implementation_needs_a_sentence_naming_both():
    reply = answers()
    reply["relationship"]["evidence"] = "Temenos said on Monday."
    result = check_evidence(reply, PAGE, "Temenos", "ING")
    assert result["relationship"] == "evidence_failed"
    assert result["lifecycle_status"] == "passed"


def test_sentence_not_on_the_page_fails():
    reply = answers()
    reply["evidence_status"]["evidence"] = "ING chose Temenos."
    assert check_evidence(reply, PAGE, "Temenos", "ING")["evidence_status"] == "evidence_failed"


def test_curly_quotes_still_match():
    page = "ING said \u201cwe went live on Temenos\u201d in May."
    reply = answers()
    reply["relationship"]["evidence"] = 'ING said "we went  live on Temenos" in May.'
    assert check_evidence(reply, page, "Temenos", "ING")["relationship"] == "passed"


def test_absence_answers_need_no_sentence():
    reply = answers(relationship="mention", lifecycle_status="unknown")
    reply["relationship"]["evidence"] = ""
    result = check_evidence(reply, PAGE, "Temenos", "ING")
    assert result["relationship"] == result["lifecycle_status"] == "not_required"


def test_institution_type_needs_the_customer_only():
    reply = answers()
    reply["institution_type"]["evidence"] = "ING is a bank."
    assert check_evidence(reply, PAGE, "Temenos", "ING")["institution_type"] == "passed"


@pytest.mark.parametrize(
    "bad",
    [
        {"relationship": "implementation"},
        {"relationship": None},
        {"relationship": {"choice": ["implementation"], "evidence": "x", "reason": "r"}},
        {"relationship": {"choice": "implementation", "evidence": None, "reason": "r"}},
    ],
)
def test_malformed_answers_are_refused(bad):
    with pytest.raises(ValueError, match="relationship"):
        parse(json.dumps(answers() | bad))
