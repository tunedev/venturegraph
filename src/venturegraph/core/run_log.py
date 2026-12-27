"""Records of each step's work on each row, one JSON line per call."""

import hashlib
import json
from typing import NamedTuple


def content_hash(text: str) -> str:
    """The first 16 hex characters of the text's sha256."""
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def row_id(row: dict) -> str:
    """A row's id from its url, vendor and customer, ignoring case and outer spaces."""
    key = "|".join(row[k].strip().casefold() for k in ("url", "vendor", "customer"))
    return content_hash(key)


class Call(NamedTuple):
    step: str
    row_id: str
    prompt_hash: str
    model: str
    input_hash: str
    output: dict
    cost_usd: float
    duration_s: float
    cache: str


def to_line(call: Call) -> str:
    return json.dumps(call._asdict(), sort_keys=True)


def from_line(line: str) -> Call:
    return Call(**json.loads(line))
