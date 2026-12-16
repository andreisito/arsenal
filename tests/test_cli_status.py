import sqlite3

from typer.testing import CliRunner

from arsenal.task_pipeline.cli import app


def test_status_summarizes_stages_retries_and_failures(tmp_path):
    database = tmp_path / "state.db"
    connection = sqlite3.connect(database)
    connection.executescript(
        """
        CREATE TABLE pipeline_run (id TEXT, worker_count INTEGER, status TEXT, created_at TEXT);
        CREATE TABLE work_item (id TEXT, task_id TEXT, stage TEXT, state TEXT);
        CREATE TABLE stage_attempt (id TEXT, work_item_id TEXT, attempt INTEGER);
        INSERT INTO pipeline_run VALUES ('r1', 2, 'COMPLETED', 'now');
        INSERT INTO work_item VALUES ('w1', 't1', 'normalize', 'COMPLETED');
        INSERT INTO work_item VALUES ('w2', 't2', 'normalize', 'FAILED');
        INSERT INTO work_item VALUES ('w3', 't3', 'publish', 'PENDING');
        INSERT INTO stage_attempt VALUES ('a1', 'w1', 1);
        INSERT INTO stage_attempt VALUES ('a2', 'w2', 1);
        INSERT INTO stage_attempt VALUES ('a3', 'w2', 2);
        """
    )
    connection.commit(); connection.close()
    result = CliRunner().invoke(app, ["status", "--state", str(database), "--run-id", "r1"])
    assert result.exit_code == 0
    assert "queue: 1" in result.stdout
    assert "retries: 1" in result.stdout
    assert "w2" in result.stdout
