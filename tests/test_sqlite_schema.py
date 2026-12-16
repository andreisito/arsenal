import sqlite3
from pathlib import Path

import pytest

from arsenal.task_pipeline.state.sqlite import SQLiteState


def test_initialization_is_wal_and_reopen_preserves_identity(tmp_path: Path) -> None:
    state = SQLiteState(tmp_path / "state.sqlite")
    state.initialize()
    state.initialize()
    with state.connection() as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert connection.execute("SELECT version FROM schema_migration").fetchone()[0] == 1
    state.register_task("task-1", provider="harbor", dataset="bench", revision="2.1.0",
                        source_task_id="hello", source_sha256="source", task_sha256="task")
    with state.connection() as connection:
        assert connection.execute("SELECT count(*) FROM task").fetchone()[0] == 1


def test_duplicate_work_identity_is_reused(tmp_path: Path) -> None:
    state = SQLiteState(tmp_path / "state.sqlite")
    state.initialize()
    state.register_task("task-1", provider="harbor", dataset="bench", revision="2.1.0",
                        source_task_id="hello", source_sha256="source")
    first = state.get_or_create_work("work-1", "task-1", stage="normalize", implementation_version="1")
    second = state.get_or_create_work("work-2", "task-1", stage="normalize", implementation_version="1")
    assert first["id"] == second["id"] == "work-1"
    with state.connection() as connection:
        assert connection.execute("SELECT count(*) FROM work_item").fetchone()[0] == 1
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("INSERT INTO task VALUES ('task-2','harbor','bench','2.1.0','hello','other',NULL,'PENDING',datetime('now'))")
