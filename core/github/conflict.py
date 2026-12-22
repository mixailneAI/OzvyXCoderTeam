"""Resolve rebase conflicts with an agent; abort when the answer is unusable."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from core.github import repo_ops
from core.llm_providers.base import LLMProvider
from prompts.conflict import SYSTEM_PROMPT
from subagents.base import make_agent


@dataclass
class Resolution:
    ok: bool
    files: list[str] = field(default_factory=list)
    detail: str = ""


def resolve(path: Path, provider: LLMProvider, *, continue_rebase: bool = True) -> Resolution:
    """Only the conflicted files may be rewritten; anything else aborts the rebase."""
    files = repo_ops.conflicted_files(path)
    if not files:
        return Resolution(True, [], "no conflicts")
    payload: dict[str, str] = {}
    for rel in files:
        try:
            payload[rel] = (path / rel).read_text(encoding="utf-8")
        except OSError as exc:
            repo_ops.rebase_abort(path)
            return Resolution(False, [], f"cannot read {rel}: {exc}")
    agent = make_agent(provider, "conflict", SYSTEM_PROMPT)
    result = agent.run("Resolve the merge conflicts", {"files": payload})
    written: list[str] = []
    for item in result.data.get("files") or []:
        if not isinstance(item, dict):
            continue
        rel = str(item.get("path") or "")
        content = item.get("content")
        if rel not in payload or not isinstance(content, str):
            continue
        if "<<<<<<<" in content or ">>>>>>>" in content:
            continue
        (path / rel).write_text(content, encoding="utf-8")
        written.append(rel)
    if sorted(written) != sorted(files):
        repo_ops.rebase_abort(path)
        return Resolution(False, written, "agent did not resolve every file; rebase aborted")
    for rel in written:
        added = repo_ops.add(path, [rel])
        if not added.ok:
            repo_ops.rebase_abort(path)
            return Resolution(False, written, added.output)
    if continue_rebase:
        continued = repo_ops.rebase_continue(path)
        if not continued.ok:
            repo_ops.rebase_abort(path)
            return Resolution(False, written, continued.output)
    return Resolution(True, written, "resolved")
