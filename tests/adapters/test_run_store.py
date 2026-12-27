import pytest

from venturegraph.adapters.outbound.run_store import FileRunStore
from venturegraph.core.run_log import Call


def test_calls_round_trip(tmp_path):
    store = FileRunStore(tmp_path)
    store.create({"run_id": "20261226T100000Z"})
    call = Call("rules", "a", "", "", "", {}, 0.0, 0.0, "none")
    store.append("20261226T100000Z", [call])
    assert store.calls("20261226T100000Z") == [call]


def test_latest_before_skips_unfinished_runs(tmp_path):
    store = FileRunStore(tmp_path)
    for run_id in ["20261226T100000Z", "20261226T110000Z", "20261226T120000Z"]:
        store.create({"run_id": run_id})
    store.write_report("20261226T100000Z", "done")
    assert store.latest_before("20261226T120000Z") == "20261226T100000Z"


def test_latest_before_is_none_without_finished_runs(tmp_path):
    store = FileRunStore(tmp_path)
    store.create({"run_id": "20261226T100000Z"})
    assert store.latest_before("20261226T100000Z") is None


def test_calls_of_a_missing_run_fail(tmp_path):
    store = FileRunStore(tmp_path)
    with pytest.raises(FileNotFoundError, match="no run 2026XXXX"):
        store.calls("2026XXXX")
