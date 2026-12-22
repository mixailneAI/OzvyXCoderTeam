"""mcp: v2.0 placeholder — declared, not implemented (spec 13)."""

from core.skills.base import Skill

SKILL = Skill(
    name="mcp",
    description="MCP bridge (Roblox Studio, LAN/Tailscale) — planned for v2.0.",
    system_prompt=(
        "v2.0: not implemented. MCP tools are unavailable in v1.0. "
        "State that plainly and continue with the ordinary toolset instead of inventing results."
    ),
    extra_flags={"mcp": False},
)
