from venturegraph.adapters.inbound.label_cli import label_row

ROW = {
    "vendor": "Halvard Security",
    "customer": "Fjordbank",
    "customer_country": "NO",
    "quote": "Fjordbank has gone live with Halvard, selected through a tender last spring.",
    "url": "https://example.com/story",
    "published_at": "",
    "metadata_published_at": "2026-04-24",
}


def _scripted(*answers):
    replies = iter(answers)
    return lambda prompt: next(replies)


def test_walks_the_guide_to_a_valid_implementation_label():
    ask = _scripted(
        "n",  # control
        "n",  # equity
        "y",  # uses or plans to deploy -> implementation
        "2",  # lifecycle: active
        "1",  # evidence: supported
        "y",  # fi_qualifies
        "",  # keep country NO
        "m",  # published_at from metadata
    )
    labelled = label_row(ROW, ask, say=lambda text: None)
    assert labelled["relationship_type"] == "implementation"
    assert labelled["lifecycle_status"] == "active"
    assert labelled["evidence_status"] == "supported"
    assert labelled["fi_qualifies"] == "yes"
    assert labelled["customer_country"] == "NO"
    assert labelled["published_at"] == "2026-04-24"
    assert labelled["labelled_by"] == "human"


def test_unnamed_customer_skips_lifecycle_and_fixes_evidence():
    ask = _scripted("n", "n", "n", "n", "n", "n", "n", "u", "", "")
    labelled = label_row(ROW, ask, say=lambda text: None)
    assert labelled["relationship_type"] == "unclassified"
    assert labelled["unclassified_reason"] == "insufficient_evidence"
    assert labelled["lifecycle_status"] == ""
    assert labelled["evidence_status"] == "insufficient"


def _csv(tmp_path, rows):
    import csv

    path = tmp_path / "evidence.csv"
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list({k: None for r in rows for k in r}), restval="")
        writer.writeheader()
        writer.writerows(rows)
    return path


def _read(path):
    import csv

    with path.open() as f:
        return list(csv.DictReader(f))


IMPLEMENTATION = ("n", "n", "y", "2", "1", "y", "", "m")


def test_picks_an_already_labelled_row_by_number_and_relabels_it(tmp_path):
    from venturegraph.adapters.inbound.label_cli import label_csv

    done = ROW | {"customer": "Done Bank", "relationship_type": "mention", "labelled_by": "human"}
    path = _csv(tmp_path, [ROW, done])
    shown = []
    label_csv(path, ask=_scripted("2", *IMPLEMENTATION, "q"), say=shown.append)
    rows = _read(path)
    assert rows[1]["relationship_type"] == "implementation"
    assert rows[0]["labelled_by"] == ""
    assert any("current: mention" in line for line in shown)


def test_pages_through_rows_and_filters_by_search(tmp_path):
    from venturegraph.adapters.inbound.label_cli import label_csv

    rows = [ROW | {"customer": f"Bank {i:02d}"} for i in range(1, 13)]
    path = _csv(tmp_path, rows)
    shown = []
    label_csv(path, ask=_scripted("n", "/bank 03", "q"), say=shown.append, page_size=10)
    text = "\n".join(shown)
    first_page, rest = text.split("page 2/2", 1)
    assert "Bank 10" in first_page and "Bank 11" not in first_page
    assert "Bank 11" in rest.split("page 1/1")[0]
    assert "Bank 03" in rest.split("page 1/1")[1]
    assert "Bank 04" not in rest.split("page 1/1")[1]


def test_enter_labels_the_next_unlabelled_row(tmp_path):
    from venturegraph.adapters.inbound.label_cli import label_csv

    done = ROW | {"customer": "Done Bank", "relationship_type": "mention", "labelled_by": "human"}
    path = _csv(tmp_path, [done, ROW])
    label_csv(path, ask=_scripted("", *IMPLEMENTATION, "q"), say=lambda text: None)
    rows = _read(path)
    assert rows[0]["relationship_type"] == "mention"
    assert rows[1]["relationship_type"] == "implementation"


def test_registry_country_skips_the_country_question():
    row = ROW | {
        "customer_lei": "X",
        "registry_name": "B",
        "registry_country": "GB",
        "customer_country": "GB",
    }
    shown = []
    labelled = label_row(row, _scripted("n", "n", "y", "2", "1", "y", "m"), say=shown.append)
    assert labelled["customer_country"] == "GB"
    assert labelled["fi_qualifies"] == "yes"
    assert any("institution type" in line for line in shown)


def test_registry_country_outside_the_jurisdiction_sets_fi_no_without_asking():
    row = ROW | {
        "customer_lei": "X",
        "registry_name": "B",
        "registry_country": "IN",
        "customer_country": "IN",
    }
    labelled = label_row(row, _scripted("n", "n", "y", "2", "1", "m"), say=lambda text: None)
    assert labelled["fi_qualifies"] == "no"
    assert labelled["customer_country"] == "IN"


def test_the_registry_match_is_shown_while_labelling():
    row = ROW | {"customer_lei": "LEI1", "registry_name": "FJORDBANK ASA", "registry_country": "NO"}
    shown = []
    label_row(row, _scripted("n", "n", "y", "2", "1", "y", "m"), say=shown.append)
    assert any("FJORDBANK ASA" in line and "LEI1" in line for line in shown)
