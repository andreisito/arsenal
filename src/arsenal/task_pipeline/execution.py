"""Claim and execute one published Harbor task per run ID."""

import json
import math
import sqlite3
from pathlib import Path
from typing import Protocol

from arsenal.task_pipeline.catalog import Catalog
from arsenal.task_pipeline.normalization.tree_manifest import tree_sha256
from arsenal.task_pipeline.state.sqlite import SQLiteState


class TaskRuntime(Protocol):
    def run_task(self, task: Path) -> dict: ...


def execute(
    catalog: Catalog, bundle_hash: str, task_id: str, run_id: str, runtime: TaskRuntime,
) -> dict:
    if not run_id.strip():
        raise ValueError("run ID must be nonempty")
    state = SQLiteState(catalog.path)
    state.initialize()
    with state.connection() as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            "SELECT * FROM generic_execution WHERE run_id = ?", (run_id,)
        ).fetchone()
        if existing is not None:
            if (existing["bundle_hash"], existing["task_id"]) != (bundle_hash, task_id):
                raise ValueError("run ID already belongs to a different bundle or task")
            return _record(existing)

        generation, eligible = catalog.select_snapshot([bundle_hash], connection=connection)
        matches = [entry for entry in eligible if entry["task_id"] == task_id]
        if not matches:
            raise ValueError("no published, evaluation-eligible bundle matches the hash and task")
        if len(matches) != 1:
            raise ValueError("bundle hash and task identify multiple catalog entries")
        entry = matches[0]
        task = Path(entry["bundle_path"]) / "tree"
        try:
            verified = not task.is_symlink() and task.is_dir() and tree_sha256(task) == bundle_hash
        except OSError as error:
            raise ValueError("published bundle tree could not be read") from error
        if not verified:
            raise ValueError("published bundle tree is missing or has a different hash")

        connection.execute(
            """INSERT INTO generic_execution
            (run_id, bundle_hash, catalog_generation, provider, dataset, revision, task_id,
             source_hash, status)
            VALUES (:run_id, :bundle_hash, :catalog_generation, :provider, :dataset, :revision,
                    :task_id, :source_hash, 'RUNNING')""",
            dict(entry, run_id=run_id, catalog_generation=generation),
        )

    status = "FAIL"
    result = {}
    try:
        response = runtime.run_task(task)
        reward = response.get("reward")
        if type(reward) in (int, float) and math.isfinite(reward):
            result["reward"] = reward
        if response.get("status") == "PASS":
            status = "PASS"
        else:
            result["reason"] = "harbor_failure"
    except TimeoutError:
        result["reason"] = "timeout"
    except KeyboardInterrupt:
        result["reason"] = "interrupted"
    except Exception:
        result["reason"] = "harbor_error"

    with state.connection() as connection, connection:
        completed = connection.execute(
            """UPDATE generic_execution
            SET status = ?, result_json = ?, finished_at = CURRENT_TIMESTAMP
            WHERE run_id = ? RETURNING *""",
            (status, json.dumps(result, allow_nan=False), run_id),
        ).fetchone()
        assert completed is not None
        return _record(completed)


def _record(row: sqlite3.Row) -> dict:
    record = dict(row)
    payload = record.pop("result_json")
    record["result"] = json.loads(payload) if payload is not None else None
    return record
