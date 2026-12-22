import pytest

from core import mcp_client, mcp_http_client
from prompts.mcp_agent import SYSTEM_PROMPT


def test_client_unavailable():
    assert mcp_client.AVAILABLE is False
    assert mcp_client.servers() == []
    assert "v2.0" in mcp_client.status()


def test_call_raises():
    with pytest.raises(NotImplementedError):
        mcp_client.call("roblox", "run", {})


def test_http_unavailable():
    assert mcp_http_client.AVAILABLE is False
    with pytest.raises(NotImplementedError):
        mcp_http_client.post(mcp_http_client.Endpoint("http://x"), {})


def test_prompt_declares_boundary():
    assert "v2.0: not implemented" in SYSTEM_PROMPT
    assert "Never invent tool results" in SYSTEM_PROMPT
