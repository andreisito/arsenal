from pathlib import Path

from typer.testing import CliRunner

from harbor.models.job.config import DatasetConfig
from harbor.models.trial.config import TaskConfig

from arsenal.task_pipeline.cli import app
from arsenal.task_pipeline.domain import load_source_config
from arsenal.task_pipeline.harbor.runtime import HarborRuntime
from arsenal.task_pipeline.source_ingestion.harbor_hub import HarborHubAdapter


async def _fake_tasks(
    self: DatasetConfig, disable_verification: bool = False
) -> list[TaskConfig]:
    return [TaskConfig(name=f"{self.name}/task", ref=f"sha-{self.version}")]


def test_three_configured_sources_resolve_to_immutable_refs(monkeypatch) -> None:
    monkeypatch.setattr(DatasetConfig, "get_task_configs", _fake_tasks)

    candidates = list(
        HarborHubAdapter(
            load_source_config(Path("config/sources.yaml")), HarborRuntime()
        ).enumerate_candidates()
    )

    assert [(c.dataset, c.revision, c.task_id) for c in candidates] == [
        ("terminal-bench", "2.1.0", "terminal-bench/task"),
        ("terminal-bench-science", "1.0.0", "terminal-bench-science/task"),
        ("tasktrove/stack-bash", "v3", "tasktrove/stack-bash/task"),
    ]
    assert all(c.revision not in {"latest", "main", "master", "head"} for c in candidates)


def test_cli_lists_pinned_sources(monkeypatch) -> None:
    monkeypatch.setattr(DatasetConfig, "get_task_configs", _fake_tasks)

    result = CliRunner().invoke(app, ["sources", "--config", "config/sources.yaml"])

    assert result.exit_code == 0
    assert result.stdout.splitlines() == [
        "harbor/terminal-bench@2.1.0\tterminal-bench/task\tevaluation",
        "harbor/terminal-bench-science@1.0.0\tterminal-bench-science/task\tevaluation",
        "harbor/tasktrove/stack-bash@v3\ttasktrove/stack-bash/task\tingestion-scale",
    ]
