from __future__ import annotations

from dataclasses import dataclass
import errno
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable

from harbor.models.job.config import JobConfig
from harbor.models.trial.config import AgentConfig
from harbor.models.trial.config import EnvironmentConfig, TaskConfig

from arsenal.task_pipeline.catalog import Catalog

EXPORT_VERSION = "2"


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


def export_id(selection: EvaluationSelection, config: JobConfig) -> str:
    identity = {
        "arsenal_config_version": EXPORT_VERSION,
        "generation": selection.generation,
        "hashes": list(selection.hashes),
        "agents": list(selection.agents),
        "config": config.model_dump(mode="json"),
    }
    return hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:16]


def write_export(destination: Path, selection: EvaluationSelection, config: JobConfig) -> Path:
    identifier = export_id(selection, config)
    export_dir = destination / "jobs" / identifier
    export_dir.parent.mkdir(parents=True, exist_ok=True)
    config_json = config.model_dump_json(indent=2) + "\n"
    sidecar = {
        "arsenal_config_version": EXPORT_VERSION,
        "config_sha256": hashlib.sha256(config_json.encode()).hexdigest(),
        "catalog_generation": selection.generation,
        "published_hashes": list(selection.hashes),
        "tasks": [
            {"task_id": task["task_id"], "bundle_hash": task["bundle_hash"], "source": {
                key: task[key] for key in ("provider", "dataset", "revision")
            }}
            for task in selection.tasks
        ],
        "agents": list(selection.agents),
        "n_concurrent_trials": config.n_concurrent_trials,
        "export_id": identifier,
    }
    documents = {
        "config.json": config_json,
        "provenance.json": json.dumps(sidecar, indent=2, sort_keys=True) + "\n",
    }
    with TemporaryDirectory(dir=export_dir.parent) as temporary:
        pending = Path(temporary)
        for filename, contents in documents.items():
            (pending / filename).write_text(contents)
        try:
            pending.rename(export_dir)
        except OSError as error:
            if error.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                raise
            if any((export_dir / name).read_text() != contents for name, contents in documents.items()):
                raise ValueError(f"existing export conflicts with {identifier}") from error
    return export_dir


__all__ = [
    "EvaluationSelection", "SelectionError", "build_job_config", "export_id", "resolve_selection", "select_matrix", "write_export",
]
import hashlib
import json
from pathlib import Path

from harbor.models.job.config import JobConfig
from harbor.models.trial.config import EnvironmentConfig, TaskConfig
