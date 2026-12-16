import asyncio
import json
from uuid import uuid4

import pytest

from arsenal.task_pipeline.catalog import Catalog
from arsenal.task_pipeline.harbor.submission import submit_export
from arsenal.task_pipeline.job_config import build_job_config, resolve_selection, write_export
from arsenal.task_pipeline.normalization.tree_manifest import tree_sha256


def test_submit_consumes_native_config_and_rechecks_eligibility(tmp_path, monkeypatch):
    tree = tmp_path / "task"
    tree.mkdir()
    instruction = tree / "instruction.md"
    instruction.write_text("demo")
    digest = tree_sha256(tree)
    catalog = Catalog(tmp_path / "catalog.sqlite")
    catalog.record(
        {"provider": "harbor", "dataset": "demo", "revision": "1", "task_id": "task", "use_policy": "evaluation"},
        digest, digest, "harbor", "1", [{"check_id": "hygiene", "status": "PASS"}], tree,
    )
    selection = resolve_selection(catalog, [digest], [{"name": "nop"}])
    config = build_job_config(selection, n_concurrent_trials=2)
    config_path = write_export(tmp_path, selection, config) / "config.json"
    run_id = uuid4()
    jobs = tmp_path / "runs"
    calls = []

    class FakeJob:
        async def run(self):
            return self

    async def create(config):
        calls.append(config)
        return FakeJob()

    monkeypatch.setattr("arsenal.task_pipeline.harbor.submission.Job.create", create)
    instruction.write_text("modified")
    with pytest.raises(ValueError, match="bundle bytes do not match"):
        asyncio.run(submit_export(config_path, catalog, jobs, run_id))
    instruction.write_text("demo")

    catalog.quarantine(digest, "operator", "review")
    with pytest.raises(ValueError, match="ineligible"):
        asyncio.run(submit_export(config_path, catalog, jobs, run_id))
    assert calls == []
    catalog.reinstate(digest, "operator", "resolved")

    asyncio.run(submit_export(config_path, catalog, jobs, run_id))
    assert len(calls) == 1
    assert calls[0].agents == config.agents
    assert calls[0].tasks == config.tasks
    assert calls[0].n_concurrent_trials == 2
    run_provenance = json.loads((jobs / str(run_id) / "provenance.json").read_text())
    assert run_provenance["published_hashes"] == [digest]
    assert run_provenance["catalog_generation"] == 1
    assert run_provenance["submission_catalog_generation"] == 3
    with pytest.raises(ValueError, match="already exists"):
        asyncio.run(submit_export(config_path, catalog, jobs, run_id))
    assert len(calls) == 1
