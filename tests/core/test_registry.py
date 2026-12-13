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
