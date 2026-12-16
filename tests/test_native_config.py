from pathlib import Path

from arsenal.task_pipeline.catalog import Catalog
from arsenal.task_pipeline.job_config import build_job_config, resolve_selection


def test_job_config_round_trips_two_agents_and_concurrency(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    task = tmp_path / "task"
    task.mkdir()
    (task / "task.toml").write_text("{}"); (task / "instruction.md").write_text("hello")
    digest = "a" * 64
    catalog = Catalog(tmp_path / "catalog.sqlite")
    catalog.record(
        {"provider": "hub", "dataset": "set", "revision": "1.0.0", "task_id": "task", "use_policy": "evaluation"},
        digest, "source", "default", "1", [{"check_id": "hygiene", "status": "PASS"}], Path("task"),
    )
    selection = resolve_selection(catalog, [digest], [{"name": "opencode"}, {"name": "mini-swe-agent"}])

    config = build_job_config(selection, environment={"type": "docker"}, n_concurrent_trials=2)
    round_trip = type(config).model_validate_json(config.model_dump_json())

    assert round_trip.n_concurrent_trials == 2
    assert [agent.name for agent in round_trip.agents] == ["opencode", "mini-swe-agent"]
    assert round_trip.tasks[0].path == task
