"""MCP client — v2.0: not implemented.

Declared in v1.0 so skills, prompts and the CLI can reference MCP and report its
status honestly instead of pretending to call tools that do not exist.
"""

from __future__ import annotations

from dataclasses import dataclass

AVAILABLE = False
PLANNED_VERSION = "v2.0"


@dataclass(frozen=True)
class MCPServer:
    name: str
    endpoint: str


def servers() -> list[MCPServer]:
    """v2.0: no server discovery in v1.0."""
    return []


def status() -> str:
    return f"mcp: {PLANNED_VERSION}: not implemented (no servers, no transport)"


def call(server: str, tool: str, arguments: dict) -> dict:
    raise NotImplementedError(f"{PLANNED_VERSION}: MCP call is not implemented")
