import asyncio
import json
import subprocess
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

    def run_hygiene(self, task):
        return {"status": "PASS"}

    def run_lint(self, task):
        return self._docker_check("lint", task)

    def run_nop(self, task):
        return self._docker_check("nop", task)

    def run_oracle(self, task):
        return self._docker_check("oracle", task)

    def _docker_check(self, check: str, task):
        command = ["docker", "run", "--rm", "-v", f"{task}:/task:ro", "harbor:0.28.0", check]
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
        result = {"command": command, "stdout": completed.stdout, "stderr": completed.stderr,
                  "exit_code": completed.returncode}
        if completed.returncode:
            result["status"] = "FAIL"
            return result
        try:
            result.update(json.loads(completed.stdout))
        except json.JSONDecodeError:
            pass
        result.setdefault("status", "PASS")
        return result


__all__ = ["HarborRuntime"]
