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
        assert connection.execute("SELECT MAX(version) FROM schema_migration").fetchone()[0] == 2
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


def test_migration_keeps_checkpoints_and_distinct_provenance_for_equal_bytes(tmp_path: Path) -> None:
    state = SQLiteState(tmp_path / "state.sqlite")
    state.initialize()
    state.register_task("first", provider="harbor", dataset="bench", revision="1",
                        source_task_id="hello", source_sha256="same")
    state.get_or_create_work("work", "first", stage="normalize", implementation_version="1")
    state.begin_attempt("work", "attempt")
    state.commit_stage("work", "attempt", {"object": "same"})
    with state.connection() as connection:
        connection.execute("UPDATE schema_migration SET version = 1")
        connection.execute("CREATE UNIQUE INDEX old_source_hash ON task(source_sha256)")
        connection.commit()

    state.initialize()
    state.register_task("second", provider="harbor", dataset="another", revision="1",
                        source_task_id="hello", source_sha256="same")
    with state.connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM task WHERE source_sha256 = 'same'").fetchone()[0] == 2
        assert connection.execute("SELECT status FROM stage_attempt WHERE id = 'attempt'").fetchone()[0] == "COMPLETED"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
