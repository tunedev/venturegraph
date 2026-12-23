"""Second-rater questions, and how a rating compares with the human label."""

import hashlib

from venturegraph.core.labelling import Label, validate
from venturegraph.core.registry import in_fi_jurisdiction

Answer = tuple[str, float]

_ABOUT = "About the vendor and customer named at the top of the text: "

QUESTIONS: dict[str, dict] = {
    "relationship": {
        "type": "choice",
        "instructions": _ABOUT + "what relationship does the quote state between them?",
        "criteria": {
            "acquisition": "One took control of the other, or agreed to.",
            "investment": "One took equity in, or funded, the other without control.",
            "implementation": "The customer uses, or plans to deploy, the vendor's technology.",
            "poc": "The customer is trialling or evaluating the vendor's technology.",
            "partnership": "Both agreed to collaborate, co-develop or co-sell.",
            "mention": "Both are named with no stated relationship.",
            "out_of_taxonomy": "The customer only chose or bought (tender, contract award, "
            "preferred vendor), or the vendor is a reseller or distributor.",
            "insufficient_evidence": "The customer is not named, or the text is too vague to say.",
        },
    },
    "lifecycle_status": {
        "type": "choice",
        "instructions": _ABOUT + "at the date of the text, what stage is the relationship in?",
        "criteria": {
            "planned": "Announced or agreed, not started.",
            "active": "Under way or live.",
            "completed": "Finished as intended.",
            "terminated": "Ended early, or replaced.",
            "cancelled": "Called off before it started.",
            "unknown": "The text does not say.",
        },
    },
    "evidence_status": {
        "type": "choice",
        "instructions": _ABOUT + "how well does the quote support that relationship?",
        "criteria": {
            "supported": "The quote states the relationship directly.",
            "insufficient": "The quote hints at it but does not state it.",
            "contradicted": "The quote or the article says it is not so.",
        },
    },
    "institution_type": {
        "type": "choice",
        "instructions": _ABOUT + "is the customer a financial institution of these kinds?",
        "criteria": {
            "yes": "A bank, insurer, payment or e-money institution, exchange or asset manager.",
            "no": "Any other kind of organisation.",
            "unknown": "The text does not say what kind of organisation it is.",
        },
    },
}

JEV_COLUMNS = [c for q in QUESTIONS for c in (f"jev_{q}", f"jev_confidence_{q}")]
LLM_COLUMNS = [f"llm_{q}" for q in QUESTIONS]


def to_columns(answers: dict[str, Answer]) -> dict[str, str]:
    columns = {}
    for question in QUESTIONS:
        choice, confidence = answers[question]
        columns |= {f"jev_{question}": choice, f"jev_confidence_{question}": str(confidence)}
    return columns


def llm_columns(answers: dict[str, str]) -> dict[str, str]:
    return {f"llm_{q}": answers[q] for q in QUESTIONS}


def human_answers(row: dict) -> dict[str, str]:
    """The label columns in the questions' terms, for the questions a label settles."""
    unclassified = row["relationship_type"] == "unclassified"
    relationship = row["unclassified_reason"] if unclassified else row["relationship_type"]
    answers = {"relationship": relationship, "evidence_status": row["evidence_status"]}
    if not unclassified and row["relationship_type"] != "mention":
        answers["lifecycle_status"] = row["lifecycle_status"]
    if in_fi_jurisdiction(row.get("registry_country", "")):
        answers["institution_type"] = row["fi_qualifies"]
    return answers


def review(row: dict, threshold: float) -> dict[str, str]:
    """agree, disagree or low per question a human label settles; empty otherwise or unrated."""
    if row.get("labelled_by") != "human" or not row.get("jev_relationship"):
        return {}

    def verdict(question: str, human: str) -> str:
        if row[f"jev_{question}"] != human:
            return "disagree"
        return "low" if float(row[f"jev_confidence_{question}"]) < threshold else "agree"

    return {q: verdict(q, human) for q, human in human_answers(row).items()}


def flag(row: dict, threshold: float) -> str:
    """disagree if any question disagrees, else low if any is low, else agree."""
    verdicts = set(review(row, threshold).values())
    return next((v for v in ("disagree", "low", "agree") if v in verdicts), "")


def agrees(row: dict, threshold: float) -> bool:
    """True when Jev and the second model give the same choice to every question,
    with Jev at threshold or above."""
    if not row.get("jev_relationship") or not row.get("llm_relationship"):
        return False
    return all(
        row[f"jev_{q}"] == row[f"llm_{q}"] and float(row[f"jev_confidence_{q}"]) >= threshold
        for q in QUESTIONS
    )


def machine_label(row: dict) -> dict[str, str]:
    """The label columns from Jev's answers, in the guide's terms."""
    relationship = row["jev_relationship"]
    unclassified = relationship in ("out_of_taxonomy", "insufficient_evidence")
    country = row.get("registry_country") or row.get("customer_country") or ""
    fi = row["jev_institution_type"] if in_fi_jurisdiction(country) else "no"
    return {
        "relationship_type": "unclassified" if unclassified else relationship,
        "unclassified_reason": relationship if unclassified else "",
        "lifecycle_status": "" if unclassified else row["jev_lifecycle_status"],
        "evidence_status": row["jev_evidence_status"],
        "fi_qualifies": fi if country else "unknown",
    }


def _valid(label: dict[str, str]) -> bool:
    return not validate(
        Label(
            label["relationship_type"],
            label["unclassified_reason"] or None,
            label["lifecycle_status"] or None,
            label["evidence_status"],
            label["fi_qualifies"],
            None,
        )
    )


def audited(row: dict, share: float) -> bool:
    """A stable pick of about `share` of rows, by vendor, customer and url."""
    key = f"{row['vendor']}|{row['customer']}|{row['url']}".encode()
    return int(hashlib.sha256(key).hexdigest()[:8], 16) / 16**8 < share


def triage(row: dict, threshold: float, share: float) -> str:
    """human, auto or audit: human if a human labelled it, the raters differ, or the
    agreed label breaks the guide.

    Empty for an unlabelled row missing a rating, which waits for it.
    """
    if row.get("labelled_by") == "human":
        return "human"
    if not row.get("jev_relationship") or not row.get("llm_relationship"):
        return ""
    if not agrees(row, threshold) or not _valid(machine_label(row)):
        return "human"
    return "audit" if audited(row, share) else "auto"
