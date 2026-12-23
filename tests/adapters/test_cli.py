import pytest

from venturegraph import config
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


@pytest.mark.parametrize(
    "command",
    [
        ["discover", "--brief", "x", "--out", "x.jsonl"],
        ["rate", "--csv", "x.csv", "--rater", "llm"],
    ],
)
def test_openrouter_commands_need_the_key(monkeypatch, command):
    monkeypatch.setattr(config, "load_dotenv", lambda: None)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr("sys.argv", ["venturegraph", *command])
    with pytest.raises(SystemExit) as exit_info:
        cli.main()
    assert exit_info.value.code == "OPENROUTER_API_KEY is not set in .env or the environment."
