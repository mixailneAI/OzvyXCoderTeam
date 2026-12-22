"""research: web search, fetch, docs."""

from core.skills.base import Skill

SKILL = Skill(
    name="research",
    description="Search the web, fetch pages and read official docs before deciding.",
    system_prompt=(
        "Research mode. Gather facts before proposing a solution. "
        "Every claim needs a source; mark anything unverified explicitly. "
        "Prefer official documentation over blog posts. Note version-specific behaviour."
    ),
    tools=["web_search", "fetch_url", "read_docs"],
)
