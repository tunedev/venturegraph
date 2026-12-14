import csv

from venturegraph.adapters.inbound.registry_cli import link_for, match_csv, mentions
from venturegraph.core.registry import Alias, Findings, RegistryEntity

KINGDOM = RegistryEntity(
    "2138004N9K31CATCK953", "KINGDOM BANK LIMITED", "GB", "Nottingham", "GENERAL", "ISSUED"
)
OTHER = RegistryEntity("984500A14FB6A3BA0W31", "OTHER CENTRE", "JO")
BASE = {"vendor": "Temenos", "quote": "q", "customer_country": "", "url": "u"}


def _csv(tmp_path, rows):
    path = tmp_path / "evidence.csv"
    columns = list({k: None for r in rows for k in r})
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, restval="")
        writer.writeheader()
        writer.writerows(rows)
    return path


def _read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def _found(*entities, aliases=()):
    return Findings(list(aliases), list(entities))


def _scripted(*answers):
    replies = iter(answers)
    return lambda prompt: next(replies)


def test_picked_match_fills_every_row_with_that_customer_and_asks_once(tmp_path):
    rows = [BASE | {"customer": "Kingdom Bank"}, BASE | {"customer": "Kingdom Bank"}]
    path = _csv(tmp_path, rows)
    searched = []
    lookup = lambda name: searched.append(name) or _found(OTHER, KINGDOM)  # noqa: E731
    match_csv(path, lookup, ask=_scripted("1"), say=lambda text: None)
    for row in _read(path):
        assert row["customer_lei"] == KINGDOM.lei
        assert row["registry_name"] == KINGDOM.name
        assert row["registry_country"] == "GB"
        assert row["customer_country"] == "GB"
    assert searched == ["Kingdom Bank"]


def test_zero_records_no_match_and_keeps_the_country(tmp_path):
    path = _csv(tmp_path, [BASE | {"customer": "Unknown Bank", "customer_country": "CH"}])
    match_csv(path, lambda name: _found(OTHER), ask=_scripted("0"), say=lambda text: None)
    row = _read(path)[0]
    assert row["customer_lei"] == "none"
    assert row["registry_country"] == ""
    assert row["customer_country"] == "CH"


def test_slash_searches_again_under_another_name(tmp_path):
    path = _csv(tmp_path, [BASE | {"customer": "KB"}])
    results = {"KB": _found(OTHER), "Kingdom Bank": _found(KINGDOM)}
    match_csv(path, results.get, ask=_scripted("/Kingdom Bank", "1"), say=lambda text: None)
    assert _read(path)[0]["customer_lei"] == KINGDOM.lei


def test_rows_already_matched_are_skipped(tmp_path):
    done = BASE | {"customer": "Kingdom Bank", "customer_lei": KINGDOM.lei}
    path = _csv(tmp_path, [done])
    match_csv(path, lambda name: _found(), ask=_scripted(), say=lambda text: None)
    assert _read(path)[0]["customer_lei"] == KINGDOM.lei


def test_q_stops_and_keeps_earlier_matches(tmp_path):
    rows = [BASE | {"customer": "Kingdom Bank"}, BASE | {"customer": "Other"}]
    path = _csv(tmp_path, rows)
    match_csv(path, lambda name: _found(KINGDOM), ask=_scripted("1", "q"), say=lambda text: None)
    first, second = _read(path)
    assert first["customer_lei"] == KINGDOM.lei
    assert second["customer_lei"] == ""


def test_a_match_that_changes_a_labelled_rows_country_sends_it_back_to_todo(tmp_path):
    labelled = BASE | {"customer": "Acme", "customer_country": "US", "labelled_by": "human"}
    path = _csv(tmp_path, [labelled])
    shown = []
    match_csv(path, lambda name: _found(KINGDOM), ask=_scripted("1"), say=shown.append)
    row = _read(path)[0]
    assert row["customer_country"] == "GB"
    assert row["labelled_by"] == ""
    assert any("relabel" in line for line in shown)


def test_a_match_with_the_same_country_keeps_the_label(tmp_path):
    labelled = BASE | {"customer": "Acme", "customer_country": "GB", "labelled_by": "human"}
    path = _csv(tmp_path, [labelled])
    match_csv(path, lambda name: _found(KINGDOM), ask=_scripted("1"), say=lambda text: None)
    assert _read(path)[0]["labelled_by"] == "human"


def test_rematch_offers_an_already_matched_customer_again(tmp_path):
    done = BASE | {"customer": "Acme", "customer_lei": OTHER.lei, "registry_country": "JO"}
    path = _csv(tmp_path, [done, BASE | {"customer": "Unmatched"}])
    match_csv(
        path,
        lambda name: _found(KINGDOM),
        ask=_scripted("1"),
        say=lambda text: None,
        rematch="Acme",
    )
    first, second = _read(path)
    assert first["customer_lei"] == KINGDOM.lei
    assert second["customer_lei"] == ""


def test_enter_accepts_the_suggested_match(tmp_path):
    path = _csv(tmp_path, [BASE | {"customer": "Kingdom Bank"}])
    match_csv(path, lambda name: _found(OTHER, KINGDOM), ask=_scripted(""), say=lambda t: None)
    assert _read(path)[0]["customer_lei"] == KINGDOM.lei


def test_enter_without_a_suggestion_asks_again(tmp_path):
    path = _csv(tmp_path, [BASE | {"customer": "KB"}])
    match_csv(path, lambda name: _found(OTHER), ask=_scripted("", "0"), say=lambda t: None)
    assert _read(path)[0]["customer_lei"] == "none"


def test_screen_shows_context_aliases_details_and_reasons(tmp_path):
    row = BASE | {"customer": "KB", "customer_country": "GB", "url": "https://example.com/a"}
    path = _csv(tmp_path, [row])
    alias = Alias("Kingdom Bank", "British specialist bank", (KINGDOM.lei,))
    shown = []
    match_csv(
        path,
        lambda name: _found(OTHER, KINGDOM, aliases=[alias]),
        ask=_scripted(""),
        say=shown.append,
        context=lambda r: ["KB, a specialist UK bank, went live."],
    )
    text = "\n".join(shown)
    assert "https://example.com/a" in text
    assert "KB, a specialist UK bank, went live." in text
    assert "British specialist bank" in text
    assert "Nottingham, GB" in text
    assert "via Wikidata, name match, country match" in text
    assert _read(path)[0]["customer_lei"] == KINGDOM.lei


def test_mentions_returns_up_to_three_sentences_naming_the_customer():
    text = "Intro. ANZ joined. Nothing here. anz again! Third ANZ. Fourth ANZ."
    assert mentions(text, "ANZ") == ["ANZ joined.", "anz again!", "Third ANZ."]


def test_mentions_treat_line_breaks_as_sentence_ends():
    text = "A collaborative proof of concept\nWorking with ANZ, Microsoft built a POC.\nANZ"
    assert mentions(text, "ANZ") == ["Working with ANZ, Microsoft built a POC.", "ANZ"]


def test_lookup_warnings_are_shown_and_the_user_can_still_answer(tmp_path):
    path = _csv(tmp_path, [BASE | {"customer": "KB"}])
    shown = []
    findings = Findings([], [], ["Wikidata unavailable: 503"])
    match_csv(path, lambda name: findings, ask=_scripted("0"), say=shown.append)
    assert any("Wikidata unavailable: 503" in line for line in shown)
    assert _read(path)[0]["customer_lei"] == "none"


def test_a_tie_is_called_out(tmp_path):
    a = RegistryEntity("L1", "LLOYDS BANK PLC", "GB", "London", "GENERAL", "ISSUED")
    b = RegistryEntity("L2", "LLOYDS BANK PLC", "GB", "Leeds", "GENERAL", "ISSUED")
    path = _csv(tmp_path, [BASE | {"customer": "Lloyds Bank"}])
    shown = []
    match_csv(path, lambda name: _found(a, b), ask=_scripted("2"), say=shown.append)
    assert any("tied" in line for line in shown)
    assert _read(path)[0]["customer_lei"] == "L2"


def test_mentions_match_whole_words_only():
    text = "ING Groep signed. Pricing is open. Banking grows. Pelican AI Corp. said yes."
    assert mentions(text, "ING") == ["ING Groep signed."]
    assert mentions(text, "Pelican AI Corp.") == ["Pelican AI Corp."]


def test_enter_without_a_suggestion_does_not_search_again(tmp_path):
    path = _csv(tmp_path, [BASE | {"customer": "KB"}])
    searched = []
    lookup = lambda name: searched.append(name) or _found(OTHER)  # noqa: E731
    match_csv(path, lookup, ask=_scripted("", "", "0"), say=lambda t: None)
    assert searched == ["KB"]


LINKS = (
    ("financial services", "https://vendor.example/fs"),
    ("ANZ", "https://www.anz.com/institutional/"),
    ("Lloyds", "https://www.lloydsbank.com/business/"),
)


def test_link_for_is_the_first_link_whose_text_names_the_customer():
    assert link_for(LINKS, "Lloyds") == "https://www.lloydsbank.com/business/"
    assert link_for(LINKS, "anz") == "https://www.anz.com/institutional/"
    assert link_for(LINKS, "HSBC") == ""
    assert link_for((("PINGDOM", "https://p.example/"),), "ING") == ""


def test_the_customers_site_is_shown_and_saved(tmp_path):
    path = _csv(tmp_path, [BASE | {"customer": "Kingdom Bank"}])
    said = []
    site = lambda row: "https://www.kingdom.bank/"  # noqa: E731
    match_csv(path, lambda n: _found(KINGDOM), ask=_scripted("1"), say=said.append, site=site)
    assert "  site:  https://www.kingdom.bank/" in said
    assert _read(path)[0]["customer_site"] == "https://www.kingdom.bank/"


def test_a_customer_the_article_does_not_link_is_flagged(tmp_path):
    path = _csv(tmp_path, [BASE | {"customer": "Kingdom Bank"}])
    said = []
    match_csv(path, lambda n: _found(KINGDOM), ask=_scripted("0"), say=said.append)
    assert "  site:  none - the article does not link this customer" in said
    assert _read(path)[0]["customer_site"] == ""


def test_the_alias_whose_website_the_article_links_is_suggested(tmp_path):
    path = _csv(tmp_path, [BASE | {"customer": "Kingdom"}])
    alias = Alias("Kingdom Bank", "British bank", (KINGDOM.lei,), ("https://kingdom.bank/",))
    rival = RegistryEntity("RIVAL0000000000000000", "KINGDOM", "GB", status="ISSUED")
    shown = []
    match_csv(
        path,
        lambda name: _found(rival, KINGDOM, aliases=[alias]),
        ask=_scripted(""),
        say=shown.append,
        site=lambda r: "https://www.kingdom.bank/savings",
    )
    assert "site match, via Wikidata" in "\n".join(shown)
    assert _read(path)[0]["customer_lei"] == KINGDOM.lei


def test_a_label_saved_by_another_command_mid_match_is_kept(tmp_path):
    unlabelled = BASE | {"labelled_by": ""}
    path = _csv(
        tmp_path, [unlabelled | {"customer": "Kingdom Bank"}, unlabelled | {"customer": "Other"}]
    )

    def ask(prompt):
        if prompt.startswith("number"):
            return "q"
        rows = _read(path)
        rows[1]["labelled_by"] = "human"
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return "1"

    match_csv(path, lambda n: _found(KINGDOM), ask=ask, say=lambda text: None)
    rows = _read(path)
    assert rows[0]["customer_lei"] == KINGDOM.lei
    assert rows[1]["labelled_by"] == "human"
