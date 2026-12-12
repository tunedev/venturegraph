"""Label rules from evaluations/annotation_guide.md: decision order, compatibility and cues."""

import re
from collections.abc import Iterable
from typing import NamedTuple

LIFECYCLES = ["planned", "active", "completed", "terminated", "cancelled"]

DECISION_ORDER: list[tuple[str, tuple[str, str | None]]] = [
    ("Did one take control of the other, or agree to?", ("acquisition", None)),
    ("Did one take equity in, or fund, the other without control?", ("investment", None)),
    (
        "Does the customer use, or plan to deploy, the vendor's technology?",
        ("implementation", None),
    ),
    ("Is the customer trialling or evaluating it?", ("poc", None)),
    ("Did both agree to collaborate, co-develop or co-sell?", ("partnership", None)),
    (
        "Did the customer only choose or buy (tender, contract award, preferred vendor)?",
        ("unclassified", "out_of_taxonomy"),
    ),
    ("Are both named with no stated relationship?", ("mention", None)),
]
FALLBACK = ("unclassified", "insufficient_evidence")

_MATRIX = {
    "mention": ["completed"],
    "partnership": LIFECYCLES,
    "poc": LIFECYCLES,
    "implementation": LIFECYCLES,
    "investment": ["planned", "completed", "cancelled"],
    "acquisition": ["planned", "completed", "cancelled"],
}

_CUES = [
    (
        r"\b(select|selected|tender|award|awarded|preferred (vendor|supplier)|procure)",
        "Choosing or buying only is unclassified/out_of_taxonomy, unless the quote also says "
        "the technology is deployed or used (question 3 wins).",
    ),
    (
        r"\b(pilot|piloting|trial|proof of concept|poc|evaluat)",
        "A trial is poc. If it was rolled out after the pilot, it is implementation.",
    ),
    (
        r"\b(deploy|rolled out|roll out|gone live|went live|uses|using|implement|migrat)",
        "Deployed or in use is implementation. Check the lifecycle: planned, active or completed.",
    ),
    (
        r"\b(partner|partnership|collaborat|alliance|co-develop|co-sell)",
        "Partnership needs an agreement to collaborate. 'Customer and partner' wording on a "
        "case study usually means implementation.",
    ),
    (
        r"\b(acquir|acquisition|merger|stake|invest|series [a-z]\b|funding round)",
        "Control is acquisition; equity without control is investment.",
    ),
    (
        r"\b(one of the (largest|leading|top)|a (leading|major|large|global|top)|top-\w+)",
        "An unnamed customer is unclassified/insufficient_evidence.",
    ),
    (
        r"\b(reseller|distributor|resell)",
        "Resellers and distributors are unclassified/out_of_taxonomy.",
    ),
    (
        r"\b(replaced|switched from|decommission|ended|terminated)",
        "A deployment that ended is terminated; check which vendor was replaced.",
    ),
]


class Label(NamedTuple):
    relationship_type: str
    unclassified_reason: str | None
    lifecycle_status: str | None
    evidence_status: str
    fi_qualifies: str
    customer_country: str | None


def decide(answers: Iterable[bool]) -> tuple[str, str | None]:
    """Walks the decision order; the first yes wins."""
    for (_, outcome), answer in zip(DECISION_ORDER, answers, strict=False):
        if answer:
            return outcome
    return FALLBACK


def allowed_lifecycles(relationship_type: str) -> list[str]:
    """Lifecycle values the compatibility matrix allows; none for unclassified."""
    if relationship_type == "unclassified":
        return []
    return [*_MATRIX[relationship_type], "unknown"]


def evidence_options(relationship_type: str, unclassified_reason: str | None) -> list[str]:
    if unclassified_reason == "insufficient_evidence":
        return ["insufficient"]
    if unclassified_reason == "out_of_taxonomy":
        return ["supported"]
    return ["supported", "insufficient", "contradicted"]


def validate(label: Label) -> list[str]:
    """Problems with a label under the guide's rules; empty when valid."""
    problems = []
    lifecycles = allowed_lifecycles(label.relationship_type)
    if label.relationship_type == "unclassified":
        if label.lifecycle_status:
            problems.append("unclassified rows leave lifecycle_status empty")
        if label.unclassified_reason not in ("out_of_taxonomy", "insufficient_evidence"):
            problems.append("unclassified rows need unclassified_reason")
    elif label.lifecycle_status not in lifecycles:
        problems.append(f"{label.relationship_type} allows lifecycle {lifecycles}")
    if label.evidence_status not in evidence_options(
        label.relationship_type, label.unclassified_reason
    ):
        problems.append(f"{label.unclassified_reason} needs a different evidence_status")
    if label.fi_qualifies not in ("yes", "no", "unknown"):
        problems.append("fi_qualifies is yes, no or unknown")
    if label.customer_country and not re.fullmatch(r"[A-Z]{2}", label.customer_country):
        problems.append("customer_country is an ISO 3166-1 alpha-2 code, e.g. GB")
    return problems


def cue_tips(quote: str) -> list[str]:
    """Guide tips for the cue words a quote contains."""
    return [tip for pattern, tip in _CUES if re.search(pattern, quote, re.IGNORECASE)]
