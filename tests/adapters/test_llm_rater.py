import json
from pathlib import Path

from venturegraph.adapters.outbound.llm_rater import parse, request
from venturegraph.core.second_rater import QUESTIONS

BODY = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "openrouter" / "rater.json").read_text()
)


def test_parse_gives_each_questions_choice():
    assert parse(BODY) == {
        "relationship": "implementation",
        "lifecycle_status": "active",
        "evidence_status": "supported",
        "institution_type": "yes",
    }


def test_the_request_limits_each_answer_to_the_questions_options():
    body = request("Vendor: V\nCustomer: C", "meta/muse-ember-1.1")
    schema = body["response_format"]["json_schema"]["schema"]
    assert schema["required"] == list(QUESTIONS)
    assert {q: p["enum"] for q, p in schema["properties"].items()} == {
        q: list(v["criteria"]) for q, v in QUESTIONS.items()
    }
    assert body["provider"] == {"require_parameters": True}
    assert body["messages"][-1] == {"role": "user", "content": "Vendor: V\nCustomer: C"}
    system = body["messages"][0]["content"]
    assert all(v["instructions"] in system for v in QUESTIONS.values())
