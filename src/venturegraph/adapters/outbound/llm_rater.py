import json

import httpx

from venturegraph.core.second_rater import QUESTIONS

_URL = "https://openrouter.ai/api/v1/chat/completions"


def _guide() -> str:
    lines = ["Answer each question about the text that follows."]
    for question, spec in QUESTIONS.items():
        options = "; ".join(f"{option} = {meaning}" for option, meaning in spec["criteria"].items())
        lines.append(f"{question}: {spec['instructions']} Options: {options}")
    return "\n".join(lines)


def request(state: str, model: str) -> dict:
    """A chat completion that must answer every question with one of its options."""
    schema = {
        "type": "object",
        "properties": {
            q: {"type": "string", "enum": list(v["criteria"])} for q, v in QUESTIONS.items()
        },
        "required": list(QUESTIONS),
        "additionalProperties": False,
    }
    return {
        "model": model,
        "messages": [{"role": "system", "content": _guide()}, {"role": "user", "content": state}],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "answers", "strict": True, "schema": schema},
        },
        "provider": {"require_parameters": True},
    }


def parse(body: dict) -> dict[str, str]:
    answers = json.loads(body["choices"][0]["message"]["content"])
    return {q: answers[q] for q in QUESTIONS}


def rate(state: str, *, api_key: str, model: str, timeout_s: float) -> dict[str, str]:
    """Asks every second-rater question about one text through OpenRouter."""
    response = httpx.post(
        _URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json=request(state, model),
        timeout=timeout_s,
    )
    response.raise_for_status()
    return parse(response.json())
