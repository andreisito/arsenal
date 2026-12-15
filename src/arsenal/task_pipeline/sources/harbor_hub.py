from collections.abc import Iterable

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


def _task_id(task: TaskConfig) -> str:
    if task.name:
        return task.name
    if task.path:
        return task.path.name
    raise ValueError("Harbor returned a task without a name or path")


__all__ = ["HarborHubAdapter"]
