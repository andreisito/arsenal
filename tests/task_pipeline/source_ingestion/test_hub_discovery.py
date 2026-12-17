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

    config = load_source_config(Path("config/sources.yaml"))
    candidates = list(HarborHubAdapter(config, HarborRuntime()).enumerate_candidates())

    assert [(c.dataset, c.revision, c.task_id) for c in candidates] == [
        (source.dataset, source.revision, f"{source.dataset}/task")
        for source in config.sources
    ]
    assert all(c.revision not in {"latest", "main", "master", "head"} for c in candidates)


def test_cli_lists_pinned_sources(monkeypatch) -> None:
    monkeypatch.setattr(DatasetConfig, "get_task_configs", _fake_tasks)

    path = Path("config/sources.yaml")
    config = load_source_config(path)
    result = CliRunner().invoke(app, ["sources", "--config", str(path)])

    assert result.exit_code == 0
    assert result.stdout.splitlines() == [
        f"{source.provider}/{source.dataset}@{source.revision}\t{source.dataset}/task\t{source.use_policy.value}"
        for source in config.sources
    ]
