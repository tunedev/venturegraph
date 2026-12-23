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


JEV_POC = {
    "jev_relationship": "poc",
    "jev_confidence_relationship": "0.62",
    "jev_lifecycle_status": "active",
    "jev_confidence_lifecycle_status": "0.91",
    "jev_evidence_status": "supported",
    "jev_confidence_evidence_status": "0.97",
    "jev_institution_type": "yes",
    "jev_confidence_institution_type": "1.0",
}
LABELLED_IMPL = {
    "relationship_type": "implementation",
    "unclassified_reason": "",
    "lifecycle_status": "active",
    "evidence_status": "supported",
    "fi_qualifies": "yes",
    "labelled_by": "human",
}


def test_jev_is_not_shown_before_the_first_label():
    shown = []
    label_row(ROW | JEV_POC, _scripted(*IMPLEMENTATION), say=shown.append)
    assert not any("jev" in line for line in shown)


def test_x_lists_only_labelled_rows_jev_flags(tmp_path):
    from venturegraph.adapters.inbound.label_cli import label_csv

    flagged = ROW | LABELLED_IMPL | JEV_POC | {"customer": "Flagged Bank"}
    agreed = flagged | {"customer": "Agreed Bank", "jev_relationship": "implementation"}
    agreed |= {"jev_confidence_relationship": "0.99"}
    unlabelled = ROW | JEV_POC | {"customer": "Todo Bank"}
    path = _csv(tmp_path, [flagged, agreed, unlabelled])
    shown = []
    label_csv(path, ask=_scripted("x", "q"), say=shown.append)
    everything, review = "\n".join(shown).rsplit("rows to label", 1)
    assert "jev=disagree" in everything and "jev=agree" in everything
    assert "Flagged Bank" in review and "Agreed Bank" not in review and "Todo Bank" not in review


def test_a_labelled_rated_row_shows_jevs_answers_beside_the_label(tmp_path):
    from venturegraph.adapters.inbound.label_cli import label_csv

    path = _csv(tmp_path, [ROW | LABELLED_IMPL | JEV_POC])
    shown = []
    label_csv(path, ask=_scripted("1", *IMPLEMENTATION, "q"), say=shown.append)
    assert "  jev: relationship poc (0.62) - you implementation  disagree" in shown
    assert "  jev: lifecycle_status active (0.91) - you active  agree" in shown


def test_labelling_a_rated_row_reveals_jevs_answers_after_it_is_saved(tmp_path):
    from venturegraph.adapters.inbound.label_cli import label_csv

    path = _csv(tmp_path, [ROW | JEV_POC])
    shown = []
    label_csv(path, ask=_scripted("1", *IMPLEMENTATION, "q"), say=shown.append)
    reveal = shown.index("  jev: relationship poc (0.62) - you implementation  disagree")
    assert reveal > next(i for i, line in enumerate(shown) if line.startswith("  quote:"))
    assert _read(path)[0]["labelled_by"] == "human"


def test_jev_answers_saved_by_another_command_mid_label_are_kept(tmp_path):
    from venturegraph.adapters.inbound.label_cli import label_csv

    path = _csv(tmp_path, [ROW, ROW | {"customer": "Other Bank"}])
    replies = iter(["1", *IMPLEMENTATION, "q"])

    def ask(prompt):
        reply = next(replies)
        if reply == "m":
            rows = _read(path)
            rows[1] = rows[1] | JEV_POC
            _write(path, rows)
        return reply

    label_csv(path, ask=ask, say=lambda text: None)
    rows = _read(path)
    assert rows[0]["labelled_by"] == "human"
    assert rows[1]["jev_relationship"] == "poc"


def _write(path, rows):
    import csv

    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list({k: None for r in rows for k in r}), restval="")
        writer.writeheader()
        writer.writerows(rows)


AUTO_IMPL = LABELLED_IMPL | {"labelled_by": "auto"}


def test_an_auto_row_is_labelled_blind_like_a_todo_row():
    shown = []
    label_row(ROW | AUTO_IMPL | JEV_POC, _scripted(*IMPLEMENTATION), say=shown.append)
    assert not any("jev" in line or "current:" in line for line in shown)


def test_auto_rows_are_listed_as_auto_without_their_answers_or_jev(tmp_path):
    from venturegraph.adapters.inbound.label_cli import label_csv

    path = _csv(tmp_path, [ROW | AUTO_IMPL | JEV_POC])
    shown = []
    label_csv(path, ask=_scripted("a", "q"), say=shown.append)
    line = next(s for s in shown if "Fjordbank" in s)
    assert "  auto  " in line
    assert "implementation" not in line and "jev=" not in line
