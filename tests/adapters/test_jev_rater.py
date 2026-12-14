import json
from pathlib import Path

from venturegraph.adapters.outbound.jev_rater import parse, state

BODY = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "typesafe" / "answers.json").read_text()
)
ROW = {"vendor": "Microsoft", "customer": "ANZ", "quote": "Working in partnership with ANZ."}


def test_parse_gives_each_questions_choice_and_confidence():
    assert parse(BODY) == {
        "relationship": ("poc", 0.62),
        "lifecycle_status": ("active", 0.91),
        "evidence_status": ("supported", 0.97),
        "institution_type": ("yes", 1.0),
    }


def test_state_names_both_parties_then_the_quote_then_the_cut_article():
    text = state(ROW, "x" * 50_000)
    assert text.startswith("Vendor: Microsoft\nCustomer: ANZ\nQuote: Working in partnership")
    assert text.endswith("\nArticle:\n" + "x" * 40_000)
