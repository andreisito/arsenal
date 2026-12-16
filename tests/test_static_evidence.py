from pathlib import Path

import pytest

from arsenal.task_pipeline.application.ingest import ingest_task
from arsenal.task_pipeline.normalization.hygiene import HygieneError
from arsenal.task_pipeline.normalization.tree_manifest import tree_sha256
from arsenal.task_pipeline.state.sqlite import EvidenceDatabase


def test_ingest_records_hygiene_failure_before_normalization(tmp_path: Path):
    task = tmp_path / "task"
    task.mkdir()
    (task / "secret.env").write_text("AKIA1234567890ABCDEF")
    evidence = tmp_path / "evidence.sqlite"
    with pytest.raises(HygieneError):
        ingest_task(task, tmp_path / "store", "task", {"key": r"AKIA[0-9A-Z]{16}"}, evidence_path=evidence)
    with EvidenceDatabase(evidence) as database:
        row = database.matching("source:" + tree_sha256(task), "hygiene", "static", "1", "unknown")
    assert row["status"] == "FAIL"
