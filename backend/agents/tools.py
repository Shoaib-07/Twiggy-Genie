
from typing import Any
import json


def get_tool_field(tool: Any, *field_names: str, default=None):
    """Read a field from an MCP Tool object or dictionary."""

    for field_name in field_names:
        if isinstance(tool, dict):
            value = tool.get(field_name)
        else:
            value = getattr(tool, field_name, None)

        if value is not None:
            return value

    return default


def convert_mcp_tools_to_groq(mcp_tools: list[Any]) -> list[dict]:
    """Convert MCP tool definitions into Groq function-calling format."""

    groq_tools = []

    for tool in mcp_tools:
        name = get_tool_field(tool, "name")
        description = get_tool_field(tool, "description", default="")

        # Support both MCP SDK naming conventions.
        input_schema = get_tool_field(
            tool,
            "inputSchema",
            "input_schema",
            default=None
        )

        # Convert Pydantic schema objects into dictionaries if needed.
        if hasattr(input_schema, "model_dump"):
            input_schema = input_schema.model_dump(by_alias=True)

        if not isinstance(input_schema, dict):
            input_schema = {
                "type": "object",
                "properties": {}
            }

        groq_tools.append({
            "type": "function",
            "function": {
                "name": name,
                "description": description or "",
                "parameters": input_schema
            }
        })

    return groq_tools


def extract_tool_result(result: Any) -> dict:
    """Extract structured data from an MCP tool response."""

    structured = get_tool_field(
        result,
        "structuredContent",
        "structured_content",
        default=None
    )

    if structured is not None:
        return structured

    content = get_tool_field(result, "content", default=[]) or []

    for item in content:
        text = get_tool_field(item, "text", default=None)

        if text:
            try:
                return json.loads(text)
            except (json.JSONDecodeError, TypeError):
                return {"message": text}

    return {"message": "Tool returned no readable result."}


def find_confirmation_id(data: Any) -> str | None:
    """Find a confirmation ID in a nested MCP response."""

    if isinstance(data, dict):
        for key, value in data.items():
            if key == "confirmation_id" and isinstance(value, str):
                return value

            found = find_confirmation_id(value)
            if found:
                return found

    elif isinstance(data, list):
        for item in data:
            found = find_confirmation_id(item)
            if found:
                return found

    return None
