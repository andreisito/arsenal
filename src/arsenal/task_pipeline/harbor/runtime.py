import asyncio
from collections.abc import Iterable
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from harbor.lint import lint_task
from harbor.models.job.config import DatasetConfig, JobConfig
from harbor.models.trial.config import AgentConfig, TaskConfig, TrialConfig
from harbor.tasks.client import TaskClient
from harbor.trial.trial import Trial

from arsenal.task_pipeline.domain import SourceDefinition
from arsenal.task_pipeline.normalization.hygiene import HygieneError, validate_task


class HarborRuntime:
    """Use the pinned Harbor APIs for dataset resolution and trials."""

    def __init__(self, trials_dir: Path = Path("trials")):
        self.trials_dir = trials_dir.resolve()

    def list_task_configs(self, source: SourceDefinition) -> Iterable[TaskConfig]:
        dataset = DatasetConfig(name=source.dataset, version=source.revision)
        # JobConfig is Harbor's public container for dataset resolution.
        JobConfig(datasets=[dataset])
        return asyncio.run(dataset.get_task_configs(disable_verification=True))

    def materialize_task_config(self, task: TaskConfig) -> Path:
        downloads = asyncio.run(TaskClient().download_tasks(
            task_ids=[task.get_task_id()],
            overwrite=task.overwrite,
            output_dir=task.download_dir,
        ))
        return downloads.results[0].path

    def run_hygiene(self, task: Path) -> dict:
        try:
            validate_task(task, task.name, {})
        except HygieneError as error:
            return {"status": "FAIL", "error": str(error)}
        return {"status": "PASS"}

    def run_lint(self, task: Path) -> dict:
        findings = lint_task(task)
        return {
            "status": "FAIL" if findings else "PASS",
            "findings": [finding.model_dump(mode="json") for finding in findings],
        }

    def run_nop(self, task: Path) -> dict:
        return asyncio.run(self._run_trial("nop", task))

    def run_oracle(self, task: Path) -> dict:
        return asyncio.run(self._run_trial("oracle", task))

    def run_task(self, task: Path) -> dict:
        # Trial configs and logs can contain credentials. Keep them in private scratch space.
        with TemporaryDirectory(prefix="arsenal-harbor-") as directory:
            trial = self._run_trial("oracle", task, trials_dir=Path(directory))
            return asyncio.run(asyncio.wait_for(trial, timeout=300))

    async def _run_trial(self, agent: str, task: Path, *, trials_dir: Path | None = None) -> dict:
        trials_dir = trials_dir or self.trials_dir
        config = TrialConfig(
            task=TaskConfig(path=task.resolve()),
            agent=AgentConfig(name=agent),
            trials_dir=trials_dir,
            trial_name=f"{agent}-{uuid4().hex}",
        )
        trial = await Trial.create(config)
        result = await trial.run()
        artifact = str(trials_dir / result.trial_name)
        exceptions = result.recorded_exceptions()
        if exceptions:
            return {"status": "ERROR", "error": exceptions[0].exception_type, "artifact": artifact}
        if not result.reward_valid or result.verifier_result is None:
            return {"status": "ERROR", "error": "Harbor did not record a valid reward", "artifact": artifact}
        rewards = result.verifier_result.rewards
        return {"status": "PASS", "rewards": rewards, "reward": rewards.get("reward"), "artifact": artifact}

    @staticmethod
    def validate_job_config(config: JobConfig) -> JobConfig:
        return JobConfig.model_validate_json(config.model_dump_json())


__all__ = ["HarborRuntime"]
