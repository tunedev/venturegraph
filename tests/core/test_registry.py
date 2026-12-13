import pytest

from venturegraph.core.registry import in_fi_jurisdiction


@pytest.mark.parametrize("country", ["GB", "CH", "NO", "FR", "GR", "LI"])
def test_eea_uk_and_switzerland_qualify(country):
    assert in_fi_jurisdiction(country)


@pytest.mark.parametrize("country", ["US", "IN", "LB", "", "EL"])
def test_other_jurisdictions_do_not(country):
    assert not in_fi_jurisdiction(country)


from venturegraph.core.registry import RegistryEntity, rank, suggested  # noqa: E402

ANZ = RegistryEntity(
    "JHE42UYNWWTJB8YTTU19",
    "AUSTRALIA AND NEW ZEALAND BANKING GROUP LIMITED",
    "AU",
    "Melbourne",
    "GENERAL",
    "ISSUED",
)
ANZ_PNG = RegistryEntity(
    "549300YUNEMKRCKKKW26",
    "AUSTRALIA AND NEW ZEALAND BANKING GROUP (PNG) LIMITED",
    "PG",
    "Port Moresby",
    "GENERAL",
    "ISSUED",
)
LAPSED = RegistryEntity("X1", "Australia and New Zealand Banking Group Ltd", "AU", "", "", "LAPSED")
NOISE = RegistryEntity("X2", "A2Z", "FR", "Paris", "GENERAL", "ISSUED")


def test_name_match_after_dropping_legal_suffix_ranks_first_and_is_suggested():
    ranked = rank(
        [NOISE, ANZ_PNG, ANZ], ["ANZ", "Australia and New Zealand Banking Group"], "AU", set()
    )
    assert ranked[0] == (ANZ, ["name match", "country match"])
    assert suggested(ranked) == ANZ


def test_wikidata_linked_lei_outranks_a_name_match():
    ranked = rank([ANZ, ANZ_PNG], ["Australia and New Zealand Banking Group"], "", {ANZ_PNG.lei})
    assert ranked[0][0] == ANZ_PNG
    assert "via Wikidata" in ranked[0][1]


def test_lapsed_registration_ranks_below_a_current_one_and_says_so():
    ranked = rank([LAPSED, ANZ], ["Australia and New Zealand Banking Group"], "AU", set())
    assert [entity for entity, _ in ranked] == [ANZ, LAPSED]
    assert "LAPSED" in ranked[1][1]


def test_no_name_match_and_no_link_gives_no_suggestion():
    assert suggested(rank([NOISE, ANZ_PNG], ["ANZ"], "AU", set())) is None


def test_tied_top_candidates_give_no_suggestion():
    bank = RegistryEntity("L1", "LLOYDS BANK PLC", "GB", "London", "GENERAL", "ISSUED")
    group = RegistryEntity("L2", "LLOYDS BANKING GROUP PLC", "GB", "Edinburgh", "GENERAL", "ISSUED")
    ranked = rank(
        [group, bank], ["Lloyds", "Lloyds Bank", "Lloyds Banking Group"], "GB", {"L1", "L2"}
    )
    assert suggested(ranked) is None


def test_a_lapsed_or_inactive_top_candidate_is_not_suggested():
    gone = RegistryEntity("L3", "OLD BANK LIMITED", "GB", "", "GENERAL", "INACTIVE")
    assert suggested(rank([gone], ["Old Bank"], "GB", {"L3"})) is None


@pytest.mark.parametrize(
    "legal_name, common_name",
    [
        ("Danske Bank A/S", "Danske Bank"),
        ("BBVA, S.A.", "BBVA"),
        ("ING Groep N.V.", "ING Groep"),
        ("Svenska Handelsbanken AB (publ)", "Svenska Handelsbanken"),
    ],
)
def test_dotted_and_slashed_legal_forms_still_match_by_name(legal_name, common_name):
    entity = RegistryEntity("X", legal_name, "DK", "", "GENERAL", "ISSUED")
    assert rank([entity], [common_name], "", set())[0][1] == ["name match"]


from venturegraph.core.registry import same_site  # noqa: E402


@pytest.mark.parametrize(
    ("link", "site"),
    [
        ("https://www.business.hsbc.com/", "https://hsbc.com/"),
        ("https://www.lloydsbank.com/business/home.html", "https://lloydsbank.com/"),
        ("https://www.anz.com/institutional/", "https://www.anz.com"),
    ],
)
def test_a_link_on_the_site_or_a_subdomain_is_the_same_site(link, site):
    assert same_site(link, site)


@pytest.mark.parametrize(
    ("link", "site"),
    [
        ("https://www.lloydsbank.com/", "https://lloydsbankinggroup.com/"),
        ("https://www.anz.com/institutional/", "https://www.anz.com.au/"),
        ("", "https://hsbc.com/"),
    ],
)
def test_other_domains_are_not_the_same_site(link, site):
    assert not same_site(link, site)


LB_GROUP = RegistryEntity("549300PPXHEU2JF0AM85", "LLOYDS BANKING GROUP PLC", "GB", status="ISSUED")
LB_BANK = RegistryEntity("H7FNTJ4851HG0EXQ1Z70", "LLOYDS BANK PLC", "GB", status="ISSUED")


def test_the_entity_on_the_articles_linked_site_ranks_first_and_breaks_a_tie():
    linked = {LB_GROUP.lei, LB_BANK.lei}
    ranked = rank([LB_GROUP, LB_BANK], ["Lloyds"], "", linked, site_leis={LB_BANK.lei})
    assert ranked[0] == (LB_BANK, ["site match", "via Wikidata"])
    assert suggested(ranked) == LB_BANK
