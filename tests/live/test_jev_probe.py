import os

import pytest
from dotenv import load_dotenv

from venturegraph.adapters.outbound.jev_rater import rate, state

pytestmark = pytest.mark.live

ROW = {
    "vendor": "Temenos",
    "customer": "Kingdom Bank",
    "quote": "Kingdom Bank has gone live on Temenos core banking in the cloud.",
}


def test_jev_answers_every_question_with_an_offered_choice():
    load_dotenv()
    answers = rate(
        state(ROW, ""), api_key=os.environ["TYPESAFE_API_KEY"], model="jev-1.14.0", timeout_s=60
    )
    assert answers["relationship"][0] == "implementation"
    assert set(answers) == {
        "relationship",
        "lifecycle_status",
        "evidence_status",
        "institution_type",
    }
