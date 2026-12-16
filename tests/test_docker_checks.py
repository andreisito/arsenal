from pathlib import Path

import pytest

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


@pytest.mark.parametrize(
    ("check", "reward", "status"),
    [("oracle", 1, "PASS"), ("nop", 0, "PASS"), ("oracle", 0, "FAIL"),
     ("nop", 1, "FAIL"), ("nop", None, "ERROR")],
)
def test_binary_reward_policy(tmp_path, check, reward, status):
    class Runner:
        def run(self, check, task):
            return {"reward": reward}

    profile = Profile(family="demo", version="1", checks=[check], binary_reward=True)
    with EvidenceDatabase(tmp_path / "state.sqlite") as database:
        evidence = certify(tmp_path, "digest", profile, database, Runner()).evidence
    assert evidence[0]["status"] == status


def test_execution_error_with_zero_reward_is_retried(tmp_path):
    class Runner:
        calls = 0

        def run_nop(self, task):
            self.calls += 1
            return {"status": "ERROR" if self.calls == 1 else "PASS", "reward": 0}

    runner = RuntimeRunner(Runner())
    profile = Profile(family="demo", version="1", checks=["nop"], binary_reward=True)
    with EvidenceDatabase(tmp_path / "state.sqlite") as database:
        assert certify(tmp_path, "digest", profile, database, runner).evidence[0]["status"] == "ERROR"
        assert certify(tmp_path, "digest", profile, database, runner).status == "CERTIFIED"
        assert certify(tmp_path, "digest", profile, database, runner).evidence[0]["attempt"] == 2
    assert runner.runtime.calls == 2
