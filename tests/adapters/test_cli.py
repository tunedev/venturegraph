import pytest

from venturegraph.adapters.inbound import cli


@pytest.mark.parametrize("stop", [KeyboardInterrupt, EOFError])
def test_stopping_a_command_exits_quietly(monkeypatch, capsys, stop):
    def interrupted(*args, **kwargs):
        raise stop

    monkeypatch.setattr(cli, "label_csv", interrupted)
    monkeypatch.setattr("sys.argv", ["venturegraph", "label", "--csv", "x.csv"])
    with pytest.raises(SystemExit) as exit_info:
        cli.main()
    assert exit_info.value.code == 130
    assert "Stopped. Anything already saved is kept." in capsys.readouterr().err
