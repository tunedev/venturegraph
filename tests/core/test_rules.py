from venturegraph.core.rules import check_rows, comparison_only, names
from venturegraph.core.run_log import row_id

PHRASES = ["like", "similar to", "just as", "in the same way as", "as ... did"]


def row(**cells):
    base = {
        "url": "https://a.com/1",
        "vendor": "Temenos",
        "customer": "HSBC Holdings plc",
        "quote": "HSBC went live on Temenos.",
        "published_at": "2025-03-01",
    }
    return base | cells


def test_names_strips_legal_suffix():
    assert names("HSBC Holdings plc", "HSBC went live")


def test_names_is_false_when_absent():
    assert not names("ING", "HSBC went live")


def test_names_matches_whole_words_only():
    assert not names("ING", "HSBC is using Temenos")
    assert names("ING", "ING went live.")


def test_quote_names_both_fails_on_bare_customer_name():
    result = check_rows([row(quote="HSBC")], 5, PHRASES)
    assert result[row_id(row())]["quote_names_both"][0] is False


def test_has_date_fails_without_published_at():
    result = check_rows([row(published_at="")], 5, PHRASES)
    assert result[row_id(row())]["has_date"][0] is False


def test_listing_page_fails_above_threshold():
    rows = [row(customer=f"Bank {i}", quote=f"Bank {i} uses Temenos.") for i in range(6)]
    result = check_rows(rows, 5, PHRASES)
    assert all(not checks["listing_page"][0] for checks in result.values())
    assert next(iter(result.values()))["claims_per_source"][1] == "6 rows from this URL"


def test_empty_urls_are_not_one_listing_page():
    rows = [row(url="", customer=f"Bank {i}", quote=f"Bank {i} uses Temenos.") for i in range(6)]
    assert all(c["listing_page"][0] for c in check_rows(rows, 5, PHRASES).values())


def test_comparison_only_mention_fails():
    quote = "Barclays deployed Temenos, just as HSBC did in 2023."
    assert comparison_only("HSBC", quote, PHRASES)
    assert not comparison_only("Barclays", quote, PHRASES)


def test_comparison_check_passes_when_customer_also_named_directly():
    quote = "HSBC chose Temenos. Like HSBC, others followed."
    assert not comparison_only("HSBC", quote, PHRASES)


def test_comparison_as_did_fails():
    assert comparison_only("HSBC", "Barclays chose Temenos, as HSBC did.", PHRASES)


def test_comparison_applies_only_to_the_name_after_the_phrase():
    quote = "Like Barclays, HSBC chose Temenos."
    assert comparison_only("Barclays", quote, PHRASES)
    assert not comparison_only("HSBC", quote, PHRASES)


def test_comparison_strips_legal_suffix():
    assert comparison_only("HSBC Holdings plc", "Barclays chose Temenos, like HSBC.", PHRASES)
