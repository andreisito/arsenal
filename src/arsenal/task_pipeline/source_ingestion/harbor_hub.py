import json
import shutil
from collections.abc import Iterable
from pathlib import Path

from harbor.models.trial.config import TaskConfig

from arsenal.task_pipeline.domain import CandidateRef, SourceConfig
from arsenal.task_pipeline.harbor.runtime import HarborRuntime
from arsenal.task_pipeline.normalization.hygiene import validate_task
from arsenal.task_pipeline.normalization.tree_manifest import tree_sha256


class HarborHubAdapter:
    def __init__(self, config: SourceConfig, runtime: HarborRuntime | None = None):
        self.config = config
        self.runtime = runtime or HarborRuntime()

    def enumerate_candidates(self) -> Iterable[CandidateRef]:
        for source in self.config.sources:
            for task in self.runtime.list_task_configs(source):
                yield CandidateRef(
                    provider=source.provider,
                    dataset=source.dataset,
                    revision=source.revision,
                    task_id=_task_id(task),
                    use_policy=source.use_policy,
                )

    def materialize(self, candidate: CandidateRef, destination: Path) -> Path:
        task = next(
            task
            for source in self.config.sources
            for task in self.runtime.list_task_configs(source)
            if _candidate(source, task) == candidate
        )
        path = self.runtime.materialize_task_config(task) if task.is_git_task() or task.is_package_task() else task.path
        if path is None:
            raise ValueError("Harbor task has no local path to materialize")

        validate_task(path, candidate.task_id, self.config.leak_patterns)
        staged = destination / candidate.task_id
        staged.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(path, staged)
        manifest = candidate.model_dump(mode="json")
        manifest["source_sha256"] = tree_sha256(staged)
        (staged.parent / f"{staged.name}.source-manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n"
        )
        return staged


def _candidate(source, task: TaskConfig) -> CandidateRef:
    return CandidateRef(
        provider=source.provider,
        dataset=source.dataset,
        revision=source.revision,
        task_id=_task_id(task),
        use_policy=source.use_policy,
    )


def _task_id(task: TaskConfig) -> str:
    if task.name:
        return task.name
    if task.path:
        return task.path.name
    raise ValueError("Harbor returned a task without a name or path")


__all__ = ["HarborHubAdapter"]
