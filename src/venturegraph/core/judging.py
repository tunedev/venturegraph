"""The judge's prompt, how its reply is read, and the check on the sentences it cites."""

import json
import re

from venturegraph.core.evidence import quote_is_verbatim
from venturegraph.core.rules import names
from venturegraph.core.second_rater import QUESTIONS

_ABSENCE = {
    "relationship": {"mention", "insufficient_evidence"},
    "lifecycle_status": {"unknown"},
    "evidence_status": {"insufficient"},
    "institution_type": {"unknown"},
}

_RULES = """Evidence rules:
- For each question copy one sentence from the page, word for word, that supports your choice.
- A relationship, a lifecycle stage, or evidence "supported" or "contradicted": the sentence must
  name both companies.
- institution_type "yes" or "no": the sentence must name the customer.
- An answer that says the text is silent (mention, insufficient_evidence, unknown, insufficient):
  leave evidence empty and give the reason only.
Use no tools. Reply with JSON only, in this shape:
{"<question>": {"choice": "<option>", "evidence": "<sentence>", "reason": "<one line>"}}"""


def judge_prompt(guide: str) -> str:
    lines = [guide, "", "Questions:"]
    for question, spec in QUESTIONS.items():
        options = "; ".join(f"{option} = {meaning}" for option, meaning in spec["criteria"].items())
        lines.append(f"{question}: {spec['instructions']} Options: {options}")
    return "\n".join([*lines, "", _RULES])


def prompt_text(prompt: str, state: str) -> str:
    return f"{prompt}\n\n---\n\n{state}"


def parse(reply: str) -> dict[str, dict]:
    """The outermost JSON object in the reply, with one valid answer per question."""
    match = re.search(r"\{.*\}", reply, re.DOTALL)
    if not match:
        raise ValueError("no JSON object in the reply")
    answers = json.loads(match.group(0))
    for question, spec in QUESTIONS.items():
        answer = answers.get(question)
        if not isinstance(answer, dict) or not isinstance(answer.get("evidence", ""), str):
            raise ValueError(f"{question}: {answer!r} is not a choice with evidence")
        choice = answer.get("choice")
        if not isinstance(choice, str) or choice not in spec["criteria"]:
            raise ValueError(f"{question}: {choice!r} is not an option")
    return {q: answers[q] for q in QUESTIONS}


def _status(question: str, answer: dict, page_text: str, vendor: str, customer: str) -> str:
    if answer["choice"] in _ABSENCE[question]:
        return "not_required"
    sentence = answer.get("evidence", "")
    needed = [customer] if question == "institution_type" else [vendor, customer]
    on_page = quote_is_verbatim(sentence, page_text)
    return "passed" if on_page and all(names(n, sentence) for n in needed) else "evidence_failed"


def check_evidence(
    answers: dict[str, dict], page_text: str, vendor: str, customer: str
) -> dict[str, str]:
    """Per question: passed, evidence_failed, or not_required for an answer of absence."""
    return {q: _status(q, a, page_text, vendor, customer) for q, a in answers.items()}
