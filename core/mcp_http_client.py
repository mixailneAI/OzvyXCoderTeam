"""MCP HTTP transport — v2.0: not implemented. Kept as the declared transport seam."""

from __future__ import annotations

from dataclasses import dataclass

AVAILABLE = False
PLANNED_VERSION = "v2.0"
DEFAULT_TIMEOUT = 10.0


@dataclass(frozen=True)
class Endpoint:
    url: str
    timeout: float = DEFAULT_TIMEOUT


def post(endpoint: Endpoint, payload: dict) -> dict:
    raise NotImplementedError(f"{PLANNED_VERSION}: MCP HTTP transport is not implemented")
