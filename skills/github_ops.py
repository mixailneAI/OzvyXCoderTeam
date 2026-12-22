"""github_ops: repository operations without credentials."""

from core.skills.base import Skill

SKILL = Skill(
    name="github_ops",
    description="Create repos, commit, push and open PRs through the runtime.",
    system_prompt=(
        "GitHub mode. Propose operations; the runtime executes them. "
        "Never request, reveal or output tokens. Never put secrets in URLs. "
        "Commit messages: imperative and specific. Flag destructive operations."
    ),
    tools=["github_create_repo", "github_commit", "github_push", "github_pr"],
)
