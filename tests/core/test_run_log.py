from venturegraph.core.run_log import Call, content_hash, from_line, row_id, to_line


def test_row_id_ignores_case_and_spaces():
    a = {"url": "https://x.com/a", "vendor": "Temenos", "customer": "ING"}
    b = {"url": " https://x.com/a", "vendor": "temenos ", "customer": "ing"}
    assert row_id(a) == row_id(b)


def test_row_id_differs_by_customer():
    a = {"url": "u", "vendor": "v", "customer": "ING"}
    assert row_id(a) != row_id(a | {"customer": "ABN AMRO"})


def test_content_hash_is_16_hex_chars():
    assert len(content_hash("x")) == 16 and int(content_hash("x"), 16) >= 0


def test_call_round_trips_through_a_line():
    call = Call("rules", "r1", "p", "", "i", {"has_date": [True, ""]}, 0.0, 0.0, "none")
    assert from_line(to_line(call)) == call
