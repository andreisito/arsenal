from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
<<<<<<< HEAD
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from arsenal.task_pipeline.domain import SourceRef, UsePolicy
from arsenal.task_pipeline.policy import allows, certification_complete


class Catalog:
    """SQLite authority for published bundle visibility and its history."""
=======
from pathlib import Path
from typing import Any, Iterator


class Catalog:
    """SQLite authority for published bundle visibility."""
>>>>>>> 61d332b ([harbor-job-config-export][1/3] Resolve eligible hashes and agent selections against one SQLite catalog snapshot)

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 5000")
        try:
            yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self.connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS catalog_entry (
                    bundle_hash TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    dataset TEXT NOT NULL,
                    revision TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    source_hash TEXT NOT NULL,
<<<<<<< HEAD
                    profile_family TEXT NOT NULL,
                    profile_version TEXT NOT NULL,
                    use_policy TEXT NOT NULL,
                    evidence_json TEXT NOT NULL,
=======
                    profile_family TEXT NOT NULL DEFAULT '',
                    profile_version TEXT NOT NULL DEFAULT '',
                    use_policy TEXT NOT NULL,
                    evidence_json TEXT NOT NULL DEFAULT '[]',
>>>>>>> 61d332b ([harbor-job-config-export][1/3] Resolve eligible hashes and agent selections against one SQLite catalog snapshot)
                    allowed_uses_json TEXT NOT NULL,
                    bundle_path TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'PUBLISHED',
                    published_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (bundle_hash, provider, dataset, revision, task_id)
                );
                CREATE TABLE IF NOT EXISTS catalog_generation (
                    generation INTEGER PRIMARY KEY,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
<<<<<<< HEAD
                CREATE TABLE IF NOT EXISTS catalog_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    bundle_hash TEXT NOT NULL,
                    action TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    recorded_at TEXT NOT NULL
                );
=======
>>>>>>> 61d332b ([harbor-job-config-export][1/3] Resolve eligible hashes and agent selections against one SQLite catalog snapshot)
                """
            )
            connection.commit()

    def record_certified(
        self,
<<<<<<< HEAD
        source: SourceRef | dict[str, Any],
=======
        source: dict[str, Any] | Any,
>>>>>>> 61d332b ([harbor-job-config-export][1/3] Resolve eligible hashes and agent selections against one SQLite catalog snapshot)
        bundle_hash: str,
        source_hash: str,
        profile_family: str,
        profile_version: str,
        evidence: list[dict[str, Any]],
        bundle_path: Path,
        *,
        allowed_uses: list[str] | None = None,
<<<<<<< HEAD
        certification_status: str = "CERTIFIED",
        checks: list[object] = (),
        connection: sqlite3.Connection | None = None,
    ) -> int:
        source_data = source.model_dump() if isinstance(source, SourceRef) else source
        certification = {"status": certification_status, "evidence": evidence}
        if not certification_complete(certification, checks):
            raise ValueError("publication requires complete CERTIFIED evidence")
        uses = allowed_uses or [UsePolicy.EVALUATION.value]
        if "training" in uses and not allows(source_data["use_policy"], "training"):
            raise ValueError("training publication requires recorded source approval")
        own = connection is None
        if own:
            context = self.connection()
            connection = context.__enter__()
        assert connection is not None
        try:
            connection.execute(
                """INSERT OR IGNORE INTO catalog_entry
                (bundle_hash, provider, dataset, revision, task_id, source_hash,
                 profile_family, profile_version, use_policy, evidence_json, allowed_uses_json, bundle_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (bundle_hash, source_data["provider"], source_data["dataset"], source_data["revision"],
                 source_data["task_id"], source_hash, profile_family, profile_version,
                 getattr(source_data["use_policy"], "value", source_data["use_policy"]),
                 json.dumps(evidence, sort_keys=True), json.dumps(uses, sort_keys=True), str(bundle_path)),
            )
            if own:
                connection.commit()
            return connection.execute("SELECT COALESCE(MAX(generation), 0) FROM catalog_generation").fetchone()[0]
        finally:
            if own:
                context.__exit__(None, None, None)
=======
        **_: Any,
    ) -> int:
        if not isinstance(source, dict):
            source = source.model_dump(mode="json")
        uses = allowed_uses or ["evaluation"]
        if not evidence:
            raise ValueError("publication requires complete CERTIFIED evidence")
        with self.connection() as connection:
            cursor = connection.execute(
                """INSERT OR IGNORE INTO catalog_entry
                (bundle_hash, provider, dataset, revision, task_id, source_hash,
                 profile_family, profile_version, use_policy, evidence_json,
                 allowed_uses_json, bundle_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    bundle_hash,
                    source["provider"],
                    source["dataset"],
                    source["revision"],
                    source["task_id"],
                    source_hash,
                    profile_family,
                    profile_version,
                    getattr(source["use_policy"], "value", source["use_policy"]),
                    json.dumps(evidence, sort_keys=True),
                    json.dumps(uses, sort_keys=True),
                    str(bundle_path),
                ),
            )
            if cursor.rowcount:
                connection.execute(
                    "INSERT INTO catalog_generation(generation) "
                    "VALUES ((SELECT COALESCE(MAX(generation), 0) + 1 FROM catalog_generation))"
                )
            connection.commit()
            return self.generation()

    record = record_certified
>>>>>>> 61d332b ([harbor-job-config-export][1/3] Resolve eligible hashes and agent selections against one SQLite catalog snapshot)

    def entries(self, *, include_quarantined: bool = False) -> list[dict[str, Any]]:
        with self.connection() as connection:
            where = "" if include_quarantined else "WHERE status = 'PUBLISHED'"
<<<<<<< HEAD
            rows = connection.execute(f"SELECT * FROM catalog_entry {where} ORDER BY bundle_hash, provider, dataset, revision, task_id").fetchall()
=======
            rows = connection.execute(
                f"SELECT * FROM catalog_entry {where} "
                "ORDER BY bundle_hash, provider, dataset, revision, task_id"
            ).fetchall()
>>>>>>> 61d332b ([harbor-job-config-export][1/3] Resolve eligible hashes and agent selections against one SQLite catalog snapshot)
        return [self._row(row) for row in rows]

    def generation(self) -> int:
        with self.connection() as connection:
<<<<<<< HEAD
            return connection.execute("SELECT COALESCE(MAX(generation), 0) FROM catalog_generation").fetchone()[0]

    def select(self, bundle_hashes: list[str], use: str = "evaluation") -> list[dict[str, Any]]:
        result = []
        for entry in self.entries():
            if entry["bundle_hash"] in bundle_hashes and use in entry["allowed_uses"] and allows(entry["use_policy"], use):
                result.append(entry)
        return result

    def select_snapshot(self, bundle_hashes: list[str], use: str = "evaluation") -> tuple[int, list[dict[str, Any]]]:
        """Read the catalog generation and selected rows in one transaction."""
        with self.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM catalog_entry WHERE status = 'PUBLISHED' "
                "AND bundle_hash IN ({}) ORDER BY bundle_hash, provider, dataset, revision, task_id".format(
                    ",".join("?" for _ in bundle_hashes)
                ),
                bundle_hashes,
            ).fetchall() if bundle_hashes else []
            generation = connection.execute(
                "SELECT COALESCE(MAX(generation), 0) FROM catalog_generation"
            ).fetchone()[0]
        selected = [
            entry for entry in (self._row(row) for row in rows)
            if use in entry["allowed_uses"] and allows(entry["use_policy"], use)
        ]
        return generation, selected

    record = record_certified

    def quarantine(self, bundle_hash: str, actor: str, reason: str) -> None:
        self._set_status(bundle_hash, "QUARANTINED", "QUARANTINE", actor, reason)

    def reinstate(self, bundle_hash: str, actor: str, reason: str) -> None:
        self._set_status(bundle_hash, "PUBLISHED", "REINSTATE", actor, reason)

    def history(self, bundle_hash: str | None = None) -> list[dict[str, Any]]:
        with self.connection() as connection:
            query = "SELECT * FROM catalog_history"
            args: tuple[Any, ...] = ()
            if bundle_hash:
                query += " WHERE bundle_hash = ?"
                args = (bundle_hash,)
            rows = connection.execute(query + " ORDER BY id", args).fetchall()
        return [dict(row) for row in rows]

    def _set_status(self, bundle_hash: str, status: str, action: str, actor: str, reason: str) -> None:
        with self.connection() as connection:
            changed = connection.execute("UPDATE catalog_entry SET status = ? WHERE bundle_hash = ?", (status, bundle_hash)).rowcount
            if not changed:
                raise ValueError(f"unknown bundle hash: {bundle_hash}")
            connection.execute(
                "INSERT INTO catalog_history(bundle_hash, action, actor, reason, recorded_at) VALUES (?, ?, ?, ?, ?)",
                (bundle_hash, action, actor, reason, datetime.now(timezone.utc).isoformat()),
            )
            connection.commit()
=======
            return connection.execute(
                "SELECT COALESCE(MAX(generation), 0) FROM catalog_generation"
            ).fetchone()[0]

    def select(self, bundle_hashes: list[str], use: str = "evaluation") -> list[dict[str, Any]]:
        with self.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM catalog_entry WHERE status = 'PUBLISHED' "
                "AND bundle_hash IN ({}) ORDER BY bundle_hash, provider, dataset, revision, task_id".format(
                    ",".join("?" for _ in bundle_hashes)
                ),
                bundle_hashes,
            ).fetchall() if bundle_hashes else []
        return [
            entry for entry in (self._row(row) for row in rows)
            if use in entry["allowed_uses"] and entry["use_policy"] in {use, "ingestion-scale"}
        ]

    def select_snapshot(self, bundle_hashes: list[str], use: str = "evaluation") -> tuple[int, list[dict[str, Any]]]:
        """Read generation and selected rows from one SQLite transaction."""
        with self.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM catalog_entry WHERE status = 'PUBLISHED' "
                "AND bundle_hash IN ({}) ORDER BY bundle_hash, provider, dataset, revision, task_id".format(
                    ",".join("?" for _ in bundle_hashes)
                ),
                bundle_hashes,
            ).fetchall() if bundle_hashes else []
            generation = connection.execute(
                "SELECT COALESCE(MAX(generation), 0) FROM catalog_generation"
            ).fetchone()[0]
        selected = [
            entry for entry in (self._row(row) for row in rows)
            if use in entry["allowed_uses"] and entry["use_policy"] in {use, "ingestion-scale"}
        ]
        return generation, selected
>>>>>>> 61d332b ([harbor-job-config-export][1/3] Resolve eligible hashes and agent selections against one SQLite catalog snapshot)

    @staticmethod
    def _row(row: sqlite3.Row) -> dict[str, Any]:
        result = dict(row)
        result["evidence"] = json.loads(result.pop("evidence_json"))
        result["allowed_uses"] = json.loads(result.pop("allowed_uses_json"))
        return result


CatalogDatabase = Catalog

__all__ = ["Catalog", "CatalogDatabase"]
