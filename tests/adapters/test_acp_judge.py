import sys
from pathlib import Path

import pytest

from venturegraph.adapters.outbound.acp_judge import ask

FAKE = [sys.executable, str(Path(__file__).with_name("fake_acp_agent.py"))]


def test_chunks_are_joined_and_permission_is_denied():
    reply = ask("hello", command=FAKE, model=None, timeout_s=30)
    assert reply.text == "permission=cancelled echo=hello"


def test_reported_model_and_tokens_are_kept():
    reply = ask("hello", command=FAKE, model=None, timeout_s=30)
    assert (reply.model, reply.tokens) == ("fake-model", 42)


def test_a_slow_reply_times_out():
    with pytest.raises(TimeoutError):
        ask("sleep", command=FAKE, model=None, timeout_s=1)


@pytest.mark.live
def test_claude_answers_ok():
    command = ["npx", "-y", "@agentclientprotocol/claude-agent-acp@0.120.1"]
    reply = ask("Reply with the word OK", command=command, model="sonnet", timeout_s=300)
    assert "OK" in reply.text and reply.model.startswith("claude-sonnet")
