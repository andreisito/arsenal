from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

SCHEMA_VERSION = 2

_TASK_SCHEMA = """
    id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    dataset TEXT NOT NULL,
    revision TEXT NOT NULL,
    task_id TEXT NOT NULL,
    source_sha256 TEXT NOT NULL,
    task_sha256 TEXT,
    state TEXT NOT NULL DEFAULT 'PENDING',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (provider, dataset, revision, task_id)
"""


class SQLiteState:
    """Durable identity, checkpoint, and transition history for one pipeline."""

    def __init__(self, path: Path):
        self.path = Path(path)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        try:
            yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connection() as connection:
            if connection.execute("PRAGMA journal_mode = WAL").fetchone()[0].lower() != "wal":
                raise RuntimeError("SQLite WAL is unavailable")
            connection.executescript(
                f"""
                CREATE TABLE IF NOT EXISTS schema_migration (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL DEFAULT (datetime('now'))
                );
                CREATE TABLE IF NOT EXISTS pipeline_run (
                    id TEXT PRIMARY KEY,
                    worker_count INTEGER NOT NULL CHECK (worker_count > 0),
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                );
                CREATE TABLE IF NOT EXISTS task (
                    {_TASK_SCHEMA}
                );
                CREATE TABLE IF NOT EXISTS work_item (
                    id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL REFERENCES task(id),
                    task_hash TEXT NOT NULL,
                    work_key TEXT NOT NULL UNIQUE,
                    stage TEXT NOT NULL,
                    implementation_version TEXT NOT NULL,
                    profile_version TEXT,
                    state TEXT NOT NULL DEFAULT 'PENDING',
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    UNIQUE (task_hash, stage, implementation_version, profile_version)
                );
                CREATE TABLE IF NOT EXISTS stage_attempt (
                    id TEXT PRIMARY KEY,
                    work_item_id TEXT NOT NULL REFERENCES work_item(id),
                    attempt INTEGER NOT NULL CHECK (attempt > 0),
                    status TEXT NOT NULL,
                    evidence_json TEXT,
                    started_at TEXT NOT NULL DEFAULT (datetime('now')),
                    finished_at TEXT,
                    UNIQUE (work_item_id, attempt)
                );
                CREATE TABLE IF NOT EXISTS transition (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    work_item_id TEXT NOT NULL REFERENCES work_item(id),
                    from_state TEXT,
                    to_state TEXT NOT NULL,
                    attempt_id TEXT REFERENCES stage_attempt(id),
                    recorded_at TEXT NOT NULL DEFAULT (datetime('now'))
                );
                CREATE TABLE IF NOT EXISTS generic_execution (
                    run_id TEXT PRIMARY KEY NOT NULL,
                    bundle_hash TEXT NOT NULL,
                    catalog_generation INTEGER NOT NULL,
                    provider TEXT NOT NULL,
                    dataset TEXT NOT NULL,
                    revision TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    source_hash TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('RUNNING', 'PASS', 'FAIL')),
                    started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    finished_at TEXT,
                    result_json TEXT
                );
                """
            )
            connection.execute("PRAGMA foreign_keys = OFF")
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                version = connection.execute("SELECT MAX(version) FROM schema_migration").fetchone()[0]
                if version == 1:
                    connection.execute(f"CREATE TABLE task_v2 ({_TASK_SCHEMA})")
                    connection.execute("INSERT INTO task_v2 SELECT * FROM task")
                    connection.execute("DROP TABLE task")
                    connection.execute("ALTER TABLE task_v2 RENAME TO task")
                    if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
                        raise RuntimeError("task migration would leave invalid references")
                connection.execute(
                    "INSERT OR IGNORE INTO schema_migration(version) VALUES (?)", (SCHEMA_VERSION,)
                )

    def create_run(self, run_id: str, worker_count: int = 4, status: str = "RUNNING") -> None:
        with self.connection() as connection:
            connection.execute(
                "INSERT INTO pipeline_run(id, worker_count, status) VALUES (?, ?, ?)",
                (run_id, worker_count, status),
            )
            connection.commit()

    def register_task(
        self,
        task_id: str,
        *,
        provider: str,
        dataset: str,
        revision: str,
        source_task_id: str,
        source_sha256: str,
        task_sha256: str | None = None,
    ) -> sqlite3.Row:
        with self.connection() as connection:
            connection.execute(
                """INSERT INTO task(id, provider, dataset, revision, task_id, source_sha256, task_sha256)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(provider, dataset, revision, task_id) DO NOTHING""",
                (task_id, provider, dataset, revision, source_task_id, source_sha256, task_sha256),
            )
            connection.commit()
            row = connection.execute(
                "SELECT * FROM task WHERE provider = ? AND dataset = ? AND revision = ? AND task_id = ?",
                (provider, dataset, revision, source_task_id),
            ).fetchone()
            assert row is not None
            return row

    def get_or_create_work(
        self,
        work_id: str,
        task_id: str,
        *,
        task_hash: str | None = None,
        stage: str,
        implementation_version: str,
        profile_version: str | None = None,
    ) -> sqlite3.Row:
        with self.connection() as connection:
            if task_hash is None:
                task = connection.execute(
                    "SELECT task_sha256, source_sha256 FROM task WHERE id = ?", (task_id,)
                ).fetchone()
                if task is None:
                    raise ValueError(f"unknown task: {task_id}")
                task_hash = task["task_sha256"] or task["source_sha256"]
            work_key = ":".join(filter(None, (task_hash, stage, implementation_version, profile_version)))
            connection.execute(
                """INSERT OR IGNORE INTO work_item
                (id, task_id, task_hash, work_key, stage, implementation_version, profile_version)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (work_id, task_id, task_hash, work_key, stage, implementation_version, profile_version),
            )
            connection.commit()
            row = connection.execute("SELECT * FROM work_item WHERE work_key = ?", (work_key,)).fetchone()
            assert row is not None
            return row

    def begin_attempt(self, work_item_id: str, attempt_id: str) -> sqlite3.Row:
        """Create the next attempt and mark work running in one transaction."""
        with self.connection() as connection:
            work = connection.execute("SELECT * FROM work_item WHERE id = ?", (work_item_id,)).fetchone()
            if work is None:
                raise ValueError(f"unknown work item: {work_item_id}")
            if work["state"] == "COMPLETED":
                return connection.execute(
                    "SELECT * FROM stage_attempt WHERE work_item_id = ? ORDER BY attempt DESC LIMIT 1",
                    (work_item_id,),
                ).fetchone()
            number = connection.execute(
                "SELECT COALESCE(MAX(attempt), 0) + 1 FROM stage_attempt WHERE work_item_id = ?",
                (work_item_id,),
            ).fetchone()[0]
            connection.execute(
                "INSERT INTO stage_attempt(id, work_item_id, attempt, status) VALUES (?, ?, ?, 'RUNNING')",
                (attempt_id, work_item_id, number),
            )
            connection.execute("UPDATE work_item SET state = 'RUNNING' WHERE id = ?", (work_item_id,))
            connection.execute(
                "INSERT INTO transition(work_item_id, from_state, to_state, attempt_id) VALUES (?, ?, 'RUNNING', ?)",
                (work_item_id, work["state"], attempt_id),
            )
            connection.commit()
            return connection.execute("SELECT * FROM stage_attempt WHERE id = ?", (attempt_id,)).fetchone()

    def commit_stage(
        self, work_item_id: str, attempt_id: str, evidence: dict, *, state: str = "COMPLETED"
    ) -> None:
        """Persist evidence and its state transition atomically."""
        with self.connection() as connection:
            work = connection.execute("SELECT state FROM work_item WHERE id = ?", (work_item_id,)).fetchone()
            attempt = connection.execute(
                "SELECT status FROM stage_attempt WHERE id = ? AND work_item_id = ?",
                (attempt_id, work_item_id),
            ).fetchone()
            if work is None or attempt is None:
                raise ValueError("unknown work item or attempt")
            connection.execute(
                "UPDATE stage_attempt SET status = ?, evidence_json = ?, finished_at = datetime('now') WHERE id = ?",
                (state, json.dumps(evidence, sort_keys=True), attempt_id),
            )
            connection.execute("UPDATE work_item SET state = ? WHERE id = ?", (state, work_item_id))
            connection.execute(
                "INSERT INTO transition(work_item_id, from_state, to_state, attempt_id) VALUES (?, ?, ?, ?)",
                (work_item_id, work["state"], state, attempt_id),
            )
            connection.commit()

    def pending_work(self) -> list[sqlite3.Row]:
        with self.connection() as connection:
            return list(connection.execute("SELECT * FROM work_item WHERE state != 'COMPLETED' ORDER BY created_at, id"))

    def complete_run(self, run_id: str, status: str = "COMPLETED") -> None:
        with self.connection() as connection:
            connection.execute("UPDATE pipeline_run SET status = ? WHERE id = ?", (status, run_id))
            connection.commit()


class EvidenceDatabase:
    """Certification evidence store sharing the pipeline SQLite file boundary."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode = WAL")
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS certification_evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_digest TEXT NOT NULL, check_id TEXT NOT NULL,
                profile_family TEXT NOT NULL, profile_version TEXT NOT NULL,
                harbor_version TEXT NOT NULL, attempt INTEGER NOT NULL,
                status TEXT NOT NULL, result_json TEXT NOT NULL,
                command_json TEXT NOT NULL, artifact TEXT, duration_ms REAL NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS evidence_lookup ON certification_evidence
                (task_digest, check_id, profile_family, profile_version, harbor_version, id);
            """
        )
        self.connection.commit()

    def record(self, evidence: dict[str, Any]) -> None:
        row = dict(evidence)
        row["result_json"] = json.dumps(row.pop("result", {}), sort_keys=True)
        row["command_json"] = json.dumps(row.pop("command", {}), sort_keys=True)
        self.connection.execute(
            "INSERT INTO certification_evidence "
            "(task_digest, check_id, profile_family, profile_version, harbor_version, "
            "attempt, status, result_json, command_json, artifact, duration_ms) "
            "VALUES (:task_digest, :check_id, :profile_family, :profile_version, "
            ":harbor_version, :attempt, :status, :result_json, :command_json, "
            ":artifact, :duration_ms)", row,
        )
        self.connection.commit()

    def matching(self, task_digest: str, check_id: str, family: str, profile_version: str,
                 harbor_version: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT * FROM certification_evidence WHERE task_digest=? AND check_id=? "
            "AND profile_family=? AND profile_version=? AND harbor_version=? "
            "ORDER BY id DESC LIMIT 1",
            (task_digest, check_id, family, profile_version, harbor_version),
        ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["result"] = json.loads(result.pop("result_json"))
        result["command"] = json.loads(result.pop("command_json"))
        return result

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "EvidenceDatabase":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
__all__ = ["EvidenceDatabase", "SQLiteState"]
