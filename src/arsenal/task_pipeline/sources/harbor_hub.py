import hashlib
import json
import shutil
from collections.abc import Iterable
from pathlib import Path

from harbor.models.trial.config import TaskConfig

from arsenal.task_pipeline.domain import CandidateRef, SourceConfig
from arsenal.task_pipeline.harbor.runtime import HarborRuntime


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
        if task.path is None:
            raise ValueError("Harbor task has no local path to materialize")

        staged = destination / candidate.task_id
        staged.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(task.path, staged)
        manifest = candidate.model_dump(mode="json")
        manifest["source_sha256"] = _tree_sha256(staged)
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


def _tree_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    for file_path in sorted(file for file in path.rglob("*") if file.is_file()):
        digest.update(file_path.relative_to(path).as_posix().encode())
        digest.update(b"\0")
        digest.update(file_path.read_bytes())
    return digest.hexdigest()


def _task_id(task: TaskConfig) -> str:
    if task.name:
        return task.name
    if task.path:
        return task.path.name
    raise ValueError("Harbor returned a task without a name or path")


__all__ = ["HarborHubAdapter"]
