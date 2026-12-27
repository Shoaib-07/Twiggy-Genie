
from typing import Any, TypedDict


class GenieState(TypedDict):
    messages: list[dict[str, Any]]
    tools: list[dict[str, Any]]
    mcp_session: Any
    trace: list[dict[str, Any]]
    pending_confirmation_id: str | None
    user_confirmed: bool
    llm_usage: list[dict[str, int]]
