"""TeamLead: task -> project -> code -> tests -> review -> verdict (spec 7.2, 20.3)."""

from __future__ import annotations

import contextlib
import logging
from collections.abc import Callable
from dataclasses import dataclass, field

from core import config as cfgmod
from core.config import Config
from core.deps import Provision, ensure_tool
from core.events import EventBus
from core.github.publish import PublishResult
from core.history import history
from core.project.project import Project
from core.sandbox.policy import PolicyError, check_path
from core.team.agent_registry import AgentRegistry
from executors.runners import RunResult, detect_language, run_file
from prompts.project_decider import SYSTEM_PROMPT as DECIDER_PROMPT
from subagents.base import AgentResult, make_agent
from ui.theme import styled
from utils.naming import files_language_tag, infer_language_tag, infer_project_name, slugify

log = logging.getLogger(__name__)

MAX_ITERATIONS = 5
Confirm = Callable[[str], bool]
Publisher = Callable[..., PublishResult]


@dataclass
class TaskResult:
    project: str
    verdict: str
    iterations: int
    files: list[str] = field(default_factory=list)
    summary: str = ""
    failures: list[str] = field(default_factory=list)
    committed: bool = False
    pushed: bool = False

    @property
    def shipped(self) -> bool:
        return self.verdict == "SHIP"


class TeamLead:
    """Coordinator (not an LLM): runs the gates and the fix loop."""

    def __init__(self, registry: AgentRegistry, cfg: Config, bus: EventBus, *,
                 confirm: Confirm | None = None,
                 echo: Callable[[str], None] = print, timeout: float = 60.0,
                 publisher: Publisher | None = None) -> None:
        self.registry = registry
        self.cfg = cfg
        self.bus = bus
        self.confirm = confirm or (lambda message: False)
        self.echo = echo
        self.timeout = timeout
        self.publisher = publisher

    def _allowed(self, message: str) -> bool:
        return True if self.cfg.mode != "confirm" else self.confirm(message)

    def _agent(self, name: str, task: str, context: dict | None = None) -> AgentResult:
        self.bus.emit("agent_start", agent=name, task=task)
        result = self.registry.get(name).run(task, context)
        self.bus.emit("agent_done", agent=name, ok=bool(result.data))
        return result

    def _prompt_agent(self, name: str, prompt: str, task: str) -> AgentResult:
        self.bus.emit("agent_start", agent=name, task=task)
        result = make_agent(self.registry.provider, name, prompt).run(task)
        self.bus.emit("agent_done", agent=name, ok=bool(result.data))
        return result

    def _resolve_project(self, task: str) -> Project:
        """Never reuse active project when task language mismatches existing files."""
        wanted = infer_project_name(task)
        task_lang = infer_language_tag(task)

        if self.cfg.active_project:
            try:
                active = Project.open(self.cfg.active_project)
            except FileNotFoundError:
                active = None
            if active is not None:
                existing = active.list_files()
                file_lang = files_language_tag(existing)
                same_name = active.name == wanted or active.name.startswith(wanted.split("-")[0])
                lang_ok = (not task_lang) or (not file_lang) or (task_lang == file_lang)
                if not existing:
                    return active
                if lang_ok and (same_name or not task_lang):
                    return active
                if not lang_ok:
                    self.echo(styled(
                        f"активный проект {active.name!r} ({file_lang or '?'}) "
                        f"не подходит под задачу ({task_lang}) — создаю {wanted}",
                        "yellow",
                    ))

        name = wanted
        if name in {"project", "app", "app-js", "app-py"}:
            try:
                decision = self._prompt_agent("project_decider", DECIDER_PROMPT, task)
                candidate = str(decision.data.get("project_name") or "")
                if candidate:
                    name = slugify(candidate)
                    if task_lang and not name.endswith(task_lang):
                        name = slugify(f"{name}-{task_lang}")
            except Exception as exc:  # noqa: BLE001
                log.warning("project decider failed (%s); using %s", exc, name)

        project = Project.create(name)
        self.cfg.active_project = project.name
        try:
            cfgmod.save_config(self.cfg)
        except OSError as exc:
            self.echo(f"warning: config not persisted: {exc}")
        return project


    def _write_files(self, project: Project, items: object) -> list[str]:
        written: list[str] = []
        if not isinstance(items, list):
            return written
        for item in items:
            if not isinstance(item, dict):
                continue
            rel = str(item.get("path") or "")
            content = item.get("content")
            if not rel or not isinstance(content, str):
                continue
            try:
                project.write_file(rel, content)
            except (ValueError, OSError) as exc:
                self.echo(f"skip {rel}: {exc}")
                continue
            written.append(rel)
        return written


    @staticmethod
    def _test_targets(smoke: list[str], written: list[str]) -> list[str]:
        """Only run real test scripts — never CLI entrypoints like calc.py."""
        if smoke:
            return smoke
        names = []
        for rel in written:
            base = rel.rsplit("/", 1)[-1].lower()
            if base.startswith("test_") or base.endswith("_test.py") or base.startswith("smoke"):
                names.append(rel)
        return names

    def _provision(self, tool: str) -> Provision:
        ask = self.confirm if self.cfg.mode == "confirm" else None
        return ensure_tool(tool, confirm=ask)

    def _run_tests(self, project: Project, paths: list[str]) -> list[RunResult]:
        if not paths:
            return []
        if not self._allowed(f"Run {len(paths)} test file(s) in {project.name}? [y/n]"):
            return [RunResult([], -1, "", "execution declined by user")]
        language = detect_language(paths)
        results: list[RunResult] = []
        for rel in paths:
            try:
                target = project.safe_path(rel)
                check_path(target)
            except (ValueError, PolicyError) as exc:
                results.append(RunResult([], -1, "", str(exc)))
                continue
            try:
                result = run_file(target, language, project.path, self.timeout,
                                  provision=self._provision, sandbox=self.cfg.sandbox)
            except PolicyError as exc:
                results.append(RunResult([], -1, "", str(exc)))
                continue
            if result is None:
                results.append(RunResult([], -1, "", f"no runner for language '{language}'"))
            else:
                results.append(result)
        return results

    @staticmethod
    def _payload(result: RunResult) -> dict:
        return {
            "command": result.command,
            "exit_code": result.exit_code,
            "timed_out": result.timed_out,
            "output": result.output[:4000],
        }

    def _cycle(self, task: str, project: Project,
               prior_errors: list[str]) -> tuple[str, int, list[str], str, list[str]]:
        errors = list(prior_errors)
        files: list[str] = []
        summary = ""
        if not self._allowed(f"Generate code for '{task[:60]}'? [y/n]"):
            return "DO NOT SHIP", 0, files, "generation declined by user", errors
        generated = self._agent("coder", task, {
            "task": task, "project": project.name,
            "files": project.list_files(), "errors": errors[-5:],
        })
        written = self._write_files(project, generated.data.get("files"))
        smoke = self._write_files(project, generated.data.get("smoke_tests"))
        if not written and (generated.text or "").strip():
            self.echo(styled("coder: пустой JSON, повторный запрос…", "yellow"))
            generated = self._agent(
                "coder", task + "\n\nReturn COMPLETE JSON only. Keep each file under 80 lines.", {
                "task": task, "project": project.name,
                "files": project.list_files(), "errors": errors[-5:] + ["previous reply truncated"],
            })
            written = self._write_files(project, generated.data.get("files"))
            smoke = self._write_files(project, generated.data.get("smoke_tests"))
        if not written:
            notes = str(generated.data.get("notes") or "").strip()
            if notes:
                self.echo(styled("нужно уточнение: " + notes, "bold yellow"))
                return "CLARIFY", 0, files, notes, errors + ["clarify"]
            preview = (generated.text or "").strip().replace("\n", " ")[:400]
            self.echo(styled("coder вернул без файлов; ответ модели: " + preview, "yellow"))
            return ("DO NOT SHIP", 0, files,
                    "coder returned no files (часто лимит API — подожди 2-3 мин и повтори)",
                    errors + ["no files"])
        files = sorted(set(written) | set(smoke))
        for iteration in range(1, self.cfg.max_iterations + 1):
            self.bus.emit("iteration", number=iteration, project=project.name)
            targets = self._test_targets(smoke, written)
            if not targets:
                self.echo(styled("нет smoke/test_*.py — пропускаю запуск, иду в review", "yellow"))
                results = []
            else:
                self.bus.emit("tests_start", paths=targets, project=project.name)
                results = self._run_tests(project, targets)
            self.bus.emit("tests_done", project=project.name,
                          passed=sum(1 for r in results if r.ok),
                          failed=sum(1 for r in results if not r.ok))
            failed = [item for item in results if not item.ok]
            if failed:
                for item in failed:
                    self.echo(styled(f"FAIL {' '.join(item.command)}\n{item.output}",
                                     "bold red"))
                diagnosis = self._agent("tester", "Analyse the failing runs", {
                    "failures": [self._payload(item) for item in failed],
                })
                errors.append(str(diagnosis.data.get("summary") or diagnosis.text))
                fixed = self._agent("fixer", "Fix the failures", {
                    "errors": errors[-5:], "files": project.list_files(),
                })
                self._write_files(project, fixed.data.get("files"))
                continue
            review = self._agent("reviewer", "Review the result", {
                "task": task, "files": project.list_files(), "tests_passed": len(results),
            })
            verdict = str(review.data.get("verdict") or "FIX FIRST").upper()
            summary = str(review.data.get("summary") or review.text)
            if verdict == "SHIP":
                return "SHIP", iteration, files, summary, errors
            errors.append(summary or f"review verdict {verdict}")
            if verdict == "DO NOT SHIP":
                return "DO NOT SHIP", iteration, files, summary, errors
            fixed = self._agent("fixer", "Apply review fixes", {
                "issues": review.data.get("issues") or [], "files": project.list_files(),
            })
            self._write_files(project, fixed.data.get("files"))
        return ("DO NOT SHIP", self.cfg.max_iterations, files,
                summary or "iteration limit reached", errors)

    def run(self, task: str) -> TaskResult:
        self.bus.emit("task_start", task=task)
        project = self._resolve_project(task)
        self.echo(f"project: {project.name} ({project.path})")
        errors: list[str] = []
        files: list[str] = []
        summary = ""
        verdict = "DO NOT SHIP"
        total = 0
        for attempt in (1, 2):
            if attempt == 2:
                joined = " ".join(errors).lower()
                if "429" in joined or "rate limit" in joined or "rate_limited" in joined:
                    self.echo(styled(
                        "лимит API — не перезапускаю. Повтори задачу через пару минут.",
                        "bold yellow"))
                    break
                self.echo(styled("restarting: перезапуск с учётом ошибок…", "bold yellow"))
                self.bus.emit("task_restart", project=project.name)
            verdict, used, files, summary, errors = self._cycle(task, project, errors)
            total += used
            if verdict == "SHIP" or used == 0:
                break
        result = TaskResult(project=project.name, verdict=verdict, iterations=total,
                            files=files, summary=summary, failures=errors)
        if result.shipped and self.publisher is not None:
            published = self.publisher(project, task)
            result.committed = published.committed
            result.pushed = published.pushed
            if published.detail:
                self.echo(published.detail)
        self.bus.emit("task_done", project=project.name, verdict=verdict, iterations=total)
        with contextlib.suppress(OSError):
            history.append(task, project=project.name,
                           status=("ok" if result.shipped else
                                   "clarify" if verdict == "CLARIFY" else "error"),
                           detail=verdict)
        return result
