import os
from pathlib import Path

import pytest
from harbor.models.trial.config import TaskConfig

from arsenal.task_pipeline.domain import SourceConfig
from arsenal.task_pipeline.normalization.hygiene import HygieneError, validate_task
from arsenal.task_pipeline.source_ingestion.harbor_hub import HarborHubAdapter


FIXTURE = Path("tests/fixtures/hygiene/safe")


def test_safe_fixture_passes_and_bytes_remain_unchanged(tmp_path: Path) -> None:
    task = tmp_path / "task"
    task.mkdir()
    source = task / "instruction.md"
    source.write_bytes(FIXTURE.joinpath("instruction.md").read_bytes())
    before = source.read_bytes()

    validate_task(task, "safe-task", {"private-key": r"BEGIN [A-Z ]+ KEY"})

    assert source.read_bytes() == before


@pytest.mark.parametrize("task_id", ["../escape", "/absolute", "nested/../../escape"])
def test_rejects_traversal_in_task_id(tmp_path: Path, task_id: str) -> None:
    with pytest.raises(HygieneError, match=r"task-id") as error:
        validate_task(tmp_path, task_id, {})

    assert error.value.path == task_id


def test_rejects_link_outside_task(tmp_path: Path) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_text("outside")
    task = tmp_path / "task"
    task.mkdir()
    os.symlink(outside, task / "input.txt")

    with pytest.raises(HygieneError, match="unsafe-link"):
        validate_task(task, "task", {})


def test_allows_link_to_file_inside_task(tmp_path: Path) -> None:
    task = tmp_path / "task"
    task.mkdir()
    (task / "target.txt").write_text("safe")
    os.symlink("target.txt", task / "input.txt")

    validate_task(task, "task", {})


def test_reports_secret_path_and_rule_without_secret_value(tmp_path: Path) -> None:
    task = tmp_path / "task"
    task.mkdir()
    secret = "AKIA1234567890ABCDEF"
    (task / "config.env").write_text(f"TOKEN={secret}\n")

    with pytest.raises(HygieneError) as error:
        validate_task(task, "task", {"aws-access-key": r"AKIA[0-9A-Z]{16}"})

    assert error.value.path == "config.env"
    assert error.value.rule == "aws-access-key"
    assert secret not in str(error.value)


def test_materialize_rejects_before_copying(tmp_path: Path) -> None:
    task = tmp_path / "task"
    task.mkdir()
    (task / "config.env").write_text("TOKEN=AKIA1234567890ABCDEF\n")

    class Runtime:
        def list_task_configs(self, source):
            return [TaskConfig(path=task)]

    config = SourceConfig.model_validate(
        {
            "sources": [
                {
                    "provider": "harbor",
                    "dataset": "dataset",
                    "revision": "1.0.0",
                    "use_policy": "evaluation",
                }
            ],
            "leak_patterns": {"aws-access-key": r"AKIA[0-9A-Z]{16}"},
        }
    )
    adapter = HarborHubAdapter(config, Runtime())
    candidate = next(adapter.enumerate_candidates())
    destination = tmp_path / "staged"

    with pytest.raises(HygieneError):
        adapter.materialize(candidate, destination)

    assert not destination.exists()
