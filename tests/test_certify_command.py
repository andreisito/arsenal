from pathlib import Path

from arsenal.task_pipeline.certification import RuntimeRunner, certify
from arsenal.task_pipeline.profiles import Profile
from arsenal.task_pipeline.state.sqlite import EvidenceDatabase


class Runner:
    calls = 0
    def run_nop(self, task):
        self.calls += 1
        return {"status": "PASS"}


def test_matching_versions_reuse_evidence(tmp_path: Path):
    runner = Runner()
    profile = Profile(family="demo", version="1", checks=["nop"])
    with EvidenceDatabase(tmp_path / "state.sqlite") as database:
        assert certify(tmp_path, "same", profile, database, RuntimeRunner(runner)).status == "CERTIFIED"
        assert certify(tmp_path, "same", profile, database, RuntimeRunner(runner)).status == "CERTIFIED"
    assert runner.calls == 1
