import asyncio
from collections.abc import Iterable

from harbor.models.job.config import DatasetConfig, JobConfig
from harbor.models.trial.config import TaskConfig

from arsenal.task_pipeline.domain import SourceDefinition


class HarborRuntime:
    """Small seam around Harbor's pinned dataset resolution API."""

    def list_task_configs(self, source: SourceDefinition) -> Iterable[TaskConfig]:
        dataset = DatasetConfig(name=source.dataset, version=source.revision)
        # JobConfig is Harbor's public container for dataset resolution.
        JobConfig(datasets=[dataset])
        return asyncio.run(dataset.get_task_configs(disable_verification=True))


__all__ = ["HarborRuntime"]
