"""Parallel execution of independent agent tasks (spec 7.2)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from core.team.agent_registry import AgentRegistry
from subagents.base import AgentResult


@dataclass
class AgentTask:
    agent: str
    task: str
    context: dict | None = None


def run_parallel(tasks: list[AgentTask], registry: AgentRegistry,
                 max_workers: int = 4) -> list[AgentResult]:
    """Results keep input order; a failing task does not cancel the others."""
    if not tasks:
        return []

    def execute(item: AgentTask) -> AgentResult:
        try:
            return registry.get(item.agent).run(item.task, item.context)
        except Exception as exc:
            return AgentResult(agent=item.agent, text=f"error: {exc}", data={})

    workers = max(1, min(max_workers, len(tasks)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(execute, tasks))
