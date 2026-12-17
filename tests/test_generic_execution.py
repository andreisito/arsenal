import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from arsenal.task_pipeline.catalog import Catalog
from arsenal.task_pipeline.cli import app
from arsenal.task_pipeline.execution import execute
from arsenal.task_pipeline.harbor.runtime import HarborRuntime, Trial
from arsenal.task_pipeline.normalization.tree_manifest import tree_sha256
from arsenal.task_pipeline.publication import Publisher
from arsenal.task_pipeline.storage.content_store import ContentStore


@pytest.fixture
def published(tmp_path):
    catalog = Catalog(tmp_path / "catalog.sqlite")
    source = {
        "provider": "hub", "dataset": "examples", "revision": "1.0.0",
        "task_id": "example", "use_policy": "ingestion-scale",
    }
    tree = tmp_path / "task"
    tree.mkdir()
    (tree / "task.toml").write_text('version = "1.0"\n')
    digest = tree_sha256(tree)
    publisher = Publisher(catalog, ContentStore(tmp_path / "store"))
    bundle = publisher.publish(
        source, tree, {"tree_sha256": digest, "source_sha256": "b" * 64},
        profile_family="harbor", profile_version="1",
        evidence=[{"check_id": "oracle", "status": "PASS"}],
    )
    return catalog, digest, bundle / "tree"


def invoke(catalog, digest, task="example", run_id="trial-1"):
    return CliRunner().invoke(app, [
        "run", "--database", str(catalog.path), "--bundle-hash", digest,
        "--task", task, "--run-id", run_id,
    ])


@pytest.mark.parametrize(("status", "exit_code"), [("PASS", 0), ("FAIL", 1)])
def test_cli_persists_sanitized_result_and_replays(published, monkeypatch, status, exit_code):
    catalog, digest, tree = published
    runtime = Mock()

    def run_task(path):
        assert path == tree
        in_flight = execute(Catalog(catalog.path), digest, "example", "trial-1", runtime)
        assert in_flight["status"] == "RUNNING"
        assert in_flight["result"] is None
        return {"status": status, "reward": 0.5, "stderr": "token=private-secret"}

    runtime.run_task.side_effect = run_task
    monkeypatch.setattr("arsenal.task_pipeline.cli.HarborRuntime", lambda: runtime)
    output = invoke(catalog, digest)
    assert output.exit_code == exit_code, output.output
    record = json.loads(output.output)
    assert record["run_id"] == "trial-1"
    assert record["bundle_hash"] == digest
    assert record["catalog_generation"] == 1
    assert record["status"] == status
    assert record["started_at"] <= record["finished_at"]
    assert record["result"]["reward"] == 0.5
    assert (record["provider"], record["dataset"], record["revision"], record["task_id"]) == (
        "hub", "examples", "1.0.0", "example",
    )
    assert record["source_hash"] == "b" * 64
    database = sqlite3.connect(catalog.path)
    try:
        assert "private-secret" not in "\n".join(database.iterdump())
    finally:
        database.close()

    catalog.quarantine(digest, "operator", "withdrawn after execution")
    replay = invoke(catalog, digest)
    assert replay.exit_code == exit_code
    assert json.loads(replay.output) == record
    assert invoke(catalog, digest, task="different").exit_code == 2
    runtime.run_task.assert_called_once_with(tree)


@pytest.mark.parametrize("rejection", ["missing", "quarantined", "task", "policy", "tampered"])
def test_cli_rejects_ineligible_selection_before_harbor(published, monkeypatch, rejection):
    catalog, digest, tree = published
    runtime = Mock()
    monkeypatch.setattr("arsenal.task_pipeline.cli.HarborRuntime", lambda: runtime)
    task = "example"
    if rejection == "missing":
        digest = "a" * 64
    elif rejection == "quarantined":
        catalog.quarantine(digest, "operator", "withdrawn")
    elif rejection == "task":
        task = "../example"
    elif rejection == "policy":
        with catalog.connection() as connection, connection:
            connection.execute("""UPDATE catalog_entry SET allowed_uses_json = '["training"]'""")
    else:
        (tree / "task.toml").write_text("changed")

    assert invoke(catalog, digest, task).exit_code == 2
    runtime.run_task.assert_not_called()


@pytest.mark.parametrize(
    ("error", "reason"),
    [(TimeoutError("private-secret"), "timeout"), (RuntimeError("private-secret"), "harbor_error")],
)
def test_adapter_errors_leave_a_replayable_failure(published, error, reason):
    catalog, digest, tree = published
    runtime = Mock()
    runtime.run_task.side_effect = error

    record = execute(catalog, digest, "example", "failed", runtime)
    assert record["status"] == "FAIL"
    assert record["finished_at"]
    assert record["result"] == {"reason": reason}
    assert execute(Catalog(catalog.path), digest, "example", "failed", runtime) == record
    runtime.run_task.assert_called_once_with(tree)


def test_native_trial_uses_the_verified_path_and_temporary_artifacts(published, monkeypatch):
    catalog, digest, tree = published
    configs = []

    async def create(config):
        configs.append(config)
        (config.trials_dir / "output.log").write_text("private-secret")

        async def run():
            return SimpleNamespace(
                trial_name=config.trial_name, recorded_exceptions=list, reward_valid=True,
                verifier_result=SimpleNamespace(rewards={"reward": 1.0}),
            )

        return SimpleNamespace(run=run)

    monkeypatch.setattr(Trial, "create", create)

    record = execute(catalog, digest, "example", "native", HarborRuntime())
    config, = configs
    assert config.task.path == tree.resolve()
    assert config.agent.name == "oracle"
    assert not config.trials_dir.exists()
    assert record["result"] == {"reward": 1.0}
