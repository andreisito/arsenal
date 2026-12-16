from pathlib import Path

from harbor.models.trial.config import TaskConfig
import pytest

from arsenal.task_pipeline.application.prepare import prepare_task
from arsenal.task_pipeline.catalog import Catalog
from arsenal.task_pipeline.domain import SourceConfig
from arsenal.task_pipeline.harbor.runtime import HarborRuntime
from arsenal.task_pipeline.profiles import Profile
from arsenal.task_pipeline.source_ingestion.harbor_hub import HarborHubAdapter
from arsenal.task_pipeline.state.sqlite import SQLiteState


def test_prepare_keeps_failed_evidence_and_only_publishes_after_retry(tmp_path, monkeypatch):
    class FixtureDataset(HarborRuntime):
        def list_task_configs(self, source):
            return [TaskConfig(path=Path("tests/fixtures/harbor/hello-world").resolve())]

    config = SourceConfig.model_validate({
        "sources": [{"provider": "harbor", "dataset": "smoke", "revision": "1", "use_policy": "evaluation"}],
    })
    adapter = HarborHubAdapter(config, FixtureDataset())
    candidate = next(adapter.enumerate_candidates())
    profile = Profile(family="harbor", version="1", checks=["hygiene", "nop"], binary_reward=True)
    monkeypatch.setattr(HarborRuntime, "run_nop", lambda self, task: {"status": "ERROR"})
    with pytest.raises(ValueError, match="nop=ERROR"):
        prepare_task(adapter, candidate, tmp_path, profile)

    catalog = Catalog(tmp_path / "state.sqlite")
    assert catalog.entries() == []
    monkeypatch.setattr(HarborRuntime, "run_nop", lambda self, task: {"status": "PASS", "reward": 0})
    bundle = prepare_task(adapter, candidate, tmp_path, profile)
    assert catalog.select([bundle.name])[0]["task_id"] == "hello-world"
    state = SQLiteState(catalog.path)
    with state.connection() as connection:
        runs = connection.execute("SELECT status FROM pipeline_run ORDER BY rowid").fetchall()
    assert [row["status"] for row in runs] == ["FAILED", "COMPLETED"]
