"""A prompt answered by an agent over ACP, here the Claude ACP adapter on this box."""

import asyncio
import tempfile
from typing import Any, NamedTuple

from acp import PROTOCOL_VERSION, Client, spawn_agent_process
from acp.schema import DeniedOutcome, RequestPermissionResponse, TextContentBlock


class Reply(NamedTuple):
    text: str
    model: str
    tokens: int


class _Collector(Client):
    """Joins the agent's message chunks, keeps the model it reports, denies every permission."""

    def __init__(self) -> None:
        self.chunks: list[str] = []
        self.model = ""

    async def request_permission(self, session_id, tool_call, options, **kwargs: Any):
        return RequestPermissionResponse(outcome=DeniedOutcome(outcome="cancelled"))

    async def session_update(self, session_id, update, **kwargs: Any) -> None:
        if update.session_update == "agent_message_chunk":
            self.chunks.append(update.content.text)
        if update.session_update == "usage_update" and update.field_meta:
            self.model = update.field_meta.get("_claude/model", self.model)


async def _ask(text: str, command: list[str], model: str | None) -> Reply:
    collector = _Collector()
    async with spawn_agent_process(collector, *command) as (conn, _):
        await conn.initialize(protocol_version=PROTOCOL_VERSION)
        with tempfile.TemporaryDirectory() as cwd:
            session = await conn.new_session(cwd=cwd, mcp_servers=[])
            if model:
                [option] = [o for o in session.config_options or [] if o.category == "model"]
                await conn.set_config_option(option.id, session.session_id, model)
            result = await conn.prompt(
                session_id=session.session_id, prompt=[TextContentBlock(type="text", text=text)]
            )
    tokens = (result.field_meta or {}).get("quota", {}).get("token_count", {}).get("totalTokens", 0)
    return Reply("".join(collector.chunks), collector.model, tokens)


def ask(text: str, *, command: list[str], model: str | None, timeout_s: float) -> Reply:
    """One session, one prompt; raises TimeoutError past timeout_s."""
    return asyncio.run(asyncio.wait_for(_ask(text, command, model), timeout_s))
