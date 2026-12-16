import json
from pathlib import Path

import pytest

from arsenal.task_pipeline.state.ownership import OwnershipError, own_job


def test_second_live_owner_is_rejected_and_lock_is_released(tmp_path: Path) -> None:
    job = tmp_path / "job"
    with own_job(job, "run-1"):
        with pytest.raises(OwnershipError):
            with own_job(job, "run-1"):
                pass
        with pytest.raises(OwnershipError):
            with own_job(job, "run-3"):
                pass
    with own_job(job, "run-2"):
        pass


def test_dead_owner_is_recovered(tmp_path: Path) -> None:
    job = tmp_path / "job"
    job.mkdir()
    (job / ".arsenal-owner.json").write_text(json.dumps({"pid": 2**31 - 1, "run_id": "old"}))
    with own_job(job, "new"):
        assert (job / ".arsenal-owner.json").exists()
