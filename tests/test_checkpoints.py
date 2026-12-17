import json
from pathlib import Path

from arsenal.task_pipeline.state.sqlite import SQLiteState


def _work(state: SQLiteState) -> None:
    state.initialize()
    state.register_task("task", provider="harbor", dataset="bench", revision="1",
                        source_task_id="hello", source_sha256="source")
    state.get_or_create_work("work", "task", stage="normalize", implementation_version="1")


def test_uncommitted_evidence_is_rolled_back_on_restart(tmp_path: Path) -> None:
    state = SQLiteState(tmp_path / "state.sqlite")
    _work(state)
    state.begin_attempt("work", "attempt-1")
    with state.connection() as connection:
        connection.execute("BEGIN")
        connection.execute("UPDATE stage_attempt SET evidence_json = ? WHERE id = ?", (json.dumps({"path": "x"}), "attempt-1"))
        connection.rollback()
    with state.connection() as connection:
        attempt = connection.execute("SELECT status, evidence_json FROM stage_attempt").fetchone()
        work = connection.execute("SELECT state FROM work_item").fetchone()
    assert attempt["status"] == "RUNNING"
    assert attempt["evidence_json"] is None
    assert work["state"] == "RUNNING"


def test_stage_evidence_and_transition_commit_together(tmp_path: Path) -> None:
    state = SQLiteState(tmp_path / "state.sqlite")
    _work(state)
    state.begin_attempt("work", "attempt-1")
    state.commit_stage("work", "attempt-1", {"path": "objects/abc"})
    with state.connection() as connection:
        assert connection.execute("SELECT state FROM work_item").fetchone()[0] == "COMPLETED"
        assert connection.execute("SELECT evidence_json FROM stage_attempt").fetchone()[0] == '{"path": "objects/abc"}'
        assert connection.execute("SELECT to_state FROM transition ORDER BY id DESC").fetchone()[0] == "COMPLETED"
