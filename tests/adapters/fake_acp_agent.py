"""An ACP agent for tests: asks one permission, then replies in two chunks."""

import asyncio
from typing import Any

from acp import (
    PROTOCOL_VERSION,
    Agent,
    InitializeResponse,
    NewSessionResponse,
    PromptResponse,
    run_agent,
)
from acp.interfaces import Client
from acp.schema import (
    AgentMessageChunk,
    PermissionOption,
    TextContentBlock,
    ToolCallUpdate,
    UsageUpdate,
)


class FakeAgent(Agent):
    def on_connect(self, conn: Client) -> None:
        self._conn = conn

    async def initialize(self, protocol_version: int, **kwargs: Any) -> InitializeResponse:
        return InitializeResponse(protocol_version=PROTOCOL_VERSION)

    async def new_session(self, cwd: str, **kwargs: Any) -> NewSessionResponse:
        return NewSessionResponse(session_id="s1")

    async def prompt(self, session_id: str, prompt: list[Any], **kwargs: Any) -> PromptResponse:
        allow = PermissionOption(option_id="allow", name="Allow", kind="allow_once")
        tool = ToolCallUpdate(tool_call_id="t1", title="Read a file")
        permission = await self._conn.request_permission(
            session_id=session_id, tool_call=tool, options=[allow]
        )
        text = prompt[0].text
        if text == "sleep":
            await asyncio.sleep(5)
        for chunk in (f"permission={permission.outcome.outcome} ", f"echo={text}"):
            update = AgentMessageChunk(content=TextContentBlock(text=chunk))
            await self._conn.session_update(session_id=session_id, update=update)
        usage = UsageUpdate(used=10, size=100, field_meta={"_claude/model": "fake-model"})
        await self._conn.session_update(session_id=session_id, update=usage)
        return PromptResponse(
            stop_reason="end_turn", field_meta={"quota": {"token_count": {"totalTokens": 42}}}
        )


if __name__ == "__main__":
    asyncio.run(run_agent(FakeAgent()))
