from pathlib import Path

from arsenal.task_pipeline.certification import RuntimeRunner, certify
from arsenal.task_pipeline.profiles import Profile
from arsenal.task_pipeline.state.sqlite import EvidenceDatabase


class Runner:
    def run_nop(self, task: Path): return {"status": "PASS", "reward": 1}
    def run_oracle(self, task: Path): return {"status": "FAIL", "reward": 0}


def test_certification_requires_every_required_check(tmp_path: Path):
    profile = Profile(family="demo", version="1", checks=["nop", "oracle"])
    with EvidenceDatabase(tmp_path / "state.sqlite") as database:
        result = certify(tmp_path, "digest", profile, database, RuntimeRunner(Runner()))
    assert result.status == "FAILED"
    assert [item["status"] for item in result.evidence] == ["PASS", "FAIL"]
