from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from harbor.models.job.config import JobConfig
from harbor.models.trial.config import AgentConfig
from harbor.models.trial.config import EnvironmentConfig, TaskConfig

from arsenal.task_pipeline.catalog import Catalog


class SelectionError(ValueError):
    pass


@dataclass(frozen=True)
class EvaluationSelection:
    generation: int
    tasks: tuple[dict[str, Any], ...]
    agents: tuple[dict[str, Any], ...]

    @property
    def hashes(self) -> tuple[str, ...]:
        return tuple(task["bundle_hash"] for task in self.tasks)


def resolve_selection(
    catalog: Catalog,
    bundle_hashes: Iterable[str],
    agents: Iterable[dict[str, Any] | AgentConfig],
    *,
    use: str = "evaluation",
) -> EvaluationSelection:
    requested = list(bundle_hashes)
    generation, entries = catalog.select_snapshot(requested, use)
    selected = {entry["bundle_hash"] for entry in entries}
    missing = [bundle_hash for bundle_hash in requested if bundle_hash not in selected]
    if missing:
        raise SelectionError(f"ineligible or unknown bundle hash: {', '.join(missing)}")
    if not requested:
        raise SelectionError("at least one bundle hash is required")
    normalized_agents = tuple(
        (agent if isinstance(agent, AgentConfig) else AgentConfig.model_validate(agent))
        .model_dump(mode="json", exclude_none=True)
        for agent in agents
    )
    if not normalized_agents:
        raise SelectionError("at least one agent is required")
    return EvaluationSelection(generation, tuple(entries), normalized_agents)


select_matrix = resolve_selection


def build_job_config(
    selection: EvaluationSelection,
    *,
    environment: dict[str, Any] | EnvironmentConfig | None = None,
    n_concurrent_trials: int = 1,
    job_name: str = "arsenal-evaluation",
) -> JobConfig:
    environment_config = environment if isinstance(environment, EnvironmentConfig) else EnvironmentConfig(**(environment or {}))
    config = JobConfig(
        job_name=job_name,
        n_concurrent_trials=n_concurrent_trials,
        environment=environment_config,
        agents=[AgentConfig.model_validate(agent) for agent in selection.agents],
        tasks=[TaskConfig(path=_task_path(entry), source=f"{entry['dataset']}@{entry['revision']}") for entry in selection.tasks],
    )
    return JobConfig.model_validate_json(config.model_dump_json())


def _task_path(entry: dict[str, Any]) -> Path:
    path = Path(entry["bundle_path"]).resolve()
    return path / "tree" if (path / "tree").is_dir() else path


__all__ = [
    "EvaluationSelection", "SelectionError", "build_job_config", "resolve_selection", "select_matrix",
]
import hashlib
import json
from pathlib import Path

from harbor.models.job.config import JobConfig
from harbor.models.trial.config import EnvironmentConfig, TaskConfig

