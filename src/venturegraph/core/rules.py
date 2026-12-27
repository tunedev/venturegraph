"""Deterministic checks on evidence rows, run before any model sees them."""

import re
from collections import Counter

from venturegraph.core.run_log import row_id

CHECKS = ["quote_names_both", "has_date", "listing_page", "comparison_only"]

_SUFFIXES = {"plc", "ltd", "limited", "ag", "sa", "nv", "se", "inc", "group", "holdings", "holding"}


def _words(phrase: str) -> str:
    return r"\s+".join(re.escape(w) for w in phrase.split())


def _forms(name: str) -> set[str]:
    words = name.casefold().split()
    while len(words) > 1 and words[-1].strip(",.") in _SUFFIXES:
        words.pop()
    return {name.casefold().strip(), " ".join(words).strip(",. ")}


def mentions(name: str, text: str) -> list[tuple[int, int]]:
    """Spans where the name, or the name without legal suffixes, appears as whole words."""
    text = text.casefold()
    spans = set()
    for form in filter(None, _forms(name)):
        spans |= {m.span() for m in re.finditer(rf"(?<!\w){_words(form)}(?!\w)", text)}
    return sorted(spans)


def names(name: str, text: str) -> bool:
    return bool(mentions(name, text))


def _is_comparison(text: str, span: tuple[int, int], phrase: str) -> bool:
    before, _, after = phrase.casefold().partition("...")
    start, end = span
    if not re.search(rf"(?<!\w){_words(before)}\s+$", text[:start]):
        return False
    return not after.strip() or bool(re.match(rf"\s+{_words(after)}(?!\w)", text[end:]))


def comparison_only(customer: str, quote: str, phrases: list[str]) -> bool:
    """True when every mention of the customer sits directly inside a comparison phrase."""
    spans = mentions(customer, quote)
    text = quote.casefold()
    return bool(spans) and all(any(_is_comparison(text, s, p) for p in phrases) for s in spans)


def _names_both(row: dict) -> list:
    missing = [row[k] for k in ("vendor", "customer") if not names(row[k], row["quote"])]
    return [not missing, f"quote lacks {' and '.join(missing)}" if missing else ""]


def check_rows(rows: list[dict], listing_threshold: int, phrases: list[str]) -> dict[str, dict]:
    """Each row's id mapped to {check: [passed, reason]} for every check."""
    per_url = Counter(r["url"].strip() for r in rows if r["url"].strip())
    result = {}
    for row in rows:
        count = per_url[row["url"].strip()]
        comparison = comparison_only(row["customer"], row["quote"], phrases)
        result[row_id(row)] = {
            "quote_names_both": _names_both(row),
            "has_date": [
                bool(row["published_at"].strip()),
                "" if row["published_at"].strip() else "no published_at",
            ],
            "listing_page": [
                count <= listing_threshold,
                f"{count} rows from this URL" if count > listing_threshold else "",
            ],
            "comparison_only": [
                not comparison,
                "customer named only in a comparison" if comparison else "",
            ],
            "claims_per_source": [True, f"{count} rows from this URL"],
        }
    return result
