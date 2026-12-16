import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from uuid import uuid4

from harbor.models.job.config import DatasetConfig
from harbor.models.trial.result import TrialResult
import pytest
from typer.testing import CliRunner

from arsenal.task_pipeline.catalog import Catalog
from arsenal.task_pipeline.cli import app
from arsenal.task_pipeline.harbor.runtime import HarborRuntime
from arsenal.task_pipeline.state.sqlite import EvidenceDatabase


pytestmark = pytest.mark.skipif(
    os.getenv("ARSENAL_DOCKER_SMOKE") != "1", reason="set ARSENAL_DOCKER_SMOKE=1 to run real Docker trials",
)

DATASET = Path(__file__).resolve().parent / "fixtures" / "harbor-smoke"


def test_real_harbor_binary_task_export_and_submission(tmp_path, monkeypatch):
    subprocess.run(["docker", "info", "--format", "{{.ServerVersion}}"], check=True, timeout=30)
    root = Path(__file__).resolve().parent
    monkeypatch.setattr(
        HarborRuntime, "list_task_configs",
        lambda self, source: asyncio.run(DatasetConfig(path=DATASET).get_task_configs()),
    )
    sources = tmp_path / "sources.yaml"
    sources.write_text(
        "sources:\n"
        "  - provider: harbor\n"
        "    dataset: harbor-smoke\n"
        "    revision: '1'\n"
        "    use_policy: evaluation\n"
    )
    runner = CliRunner()
    workspace = tmp_path / "arsenal"
    prepared = runner.invoke(app, [
        "prepare", "--config", str(sources), "--profiles", str(root.parent / "config/profiles.yaml"),
        "--dataset", "harbor-smoke", "--task-id", "write-greeting", "--workspace", str(workspace),
    ])
    assert prepared.exit_code == 0, prepared.output
    catalog_path = workspace / "state.sqlite"
    entry, = Catalog(catalog_path).entries()
    digest = entry["bundle_hash"]
    expected = {"oracle": 1, "nop": 0}
    with EvidenceDatabase(catalog_path) as evidence:
        for agent, reward in expected.items():
            record = evidence.matching(digest, agent, "harbor", "1", "0.28.0")
            assert record["status"] == "PASS"
            assert record["result"]["reward"] == reward
            assert int((Path(record["artifact"]) / "verifier/reward.txt").read_text()) == reward

    agents = tmp_path / "agents.json"
    agents.write_text(json.dumps([{"name": agent} for agent in expected]))
    exported = runner.invoke(app, [
        "export", "--catalog", str(catalog_path), "--hash", digest,
        "--agents", str(agents), "--destination", str(tmp_path / "exports"), "--concurrency", "2",
    ])
    assert exported.exit_code == 0, (exported.output, exported.exception)
    config = Path(exported.stdout.strip()) / "config.json"
    harbor_cli = Path(sys.executable).with_name("harbor")
    native_jobs = tmp_path / "native-jobs"
    direct = subprocess.run(
        [str(harbor_cli), "run", "-c", str(config), "--jobs-dir", str(native_jobs), "--job-name", "smoke-direct"],
        cwd=tmp_path, capture_output=True, text=True, timeout=300,
    )
    assert direct.returncode == 0, direct.stdout + direct.stderr

    run_id = uuid4()
    jobs = tmp_path / "jobs"
    submitted = runner.invoke(app, [
        "submit", str(config), "--catalog", str(catalog_path), "--jobs-dir", str(jobs), "--run-id", str(run_id),
    ])
    assert submitted.exit_code == 0, (submitted.output, submitted.exception)
    run = jobs / str(run_id)
    assert json.loads((run / "provenance.json").read_text())["published_hashes"] == [digest]

    for job_dir in (native_jobs / "smoke-direct", run):
        assert (job_dir / "result.json").is_file()
        assert (job_dir / "lock.json").is_file()
        trials = [TrialResult.model_validate_json(path.read_text()) for path in job_dir.glob("*/result.json")]
        assert len(trials) == 2
        assert all(trial.reward_valid and not trial.recorded_exceptions() for trial in trials)
        assert {trial.agent_info.name: trial.verifier_result.rewards["reward"] for trial in trials} == expected
        for trial in trials:
            assert (job_dir / trial.trial_name / "verifier/test-stdout.txt").is_file()
        oracle = next(trial for trial in trials if trial.agent_info.name == "oracle")
        greeting = job_dir / oracle.trial_name / "artifacts/app/greeting.txt"
        assert greeting.read_text().strip() == "hello from Harbor"


def test_real_harbor_verifier_error_has_no_zero_reward(tmp_path):
    task = tmp_path / "broken-verifier"
    shutil.copytree(DATASET / "write-greeting", task)
    (task / "tests" / "test.sh").write_text("#!/bin/sh\nexit 2\n")

    evidence = HarborRuntime(trials_dir=tmp_path / "trials").run_nop(task)

    assert evidence["status"] == "ERROR"
    assert "reward" not in evidence
    result = TrialResult.model_validate_json((Path(evidence["artifact"]) / "result.json").read_text())
    assert not result.reward_valid
    assert result.recorded_exceptions()
