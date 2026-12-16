from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RunSummary:
    run_id: str
    run_status: str
    workers: int
    elapsed: str | None
    stages: dict[str, int]
    statuses: dict[str, int]
    retries: int
    queue_depth: int
    failures: tuple[str, ...]


def summarize_run(database: Path, run_id: str) -> RunSummary:
    """Summarize durable records without exposing task identifiers as metrics."""
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    try:
        run = connection.execute(
            "SELECT id, status, worker_count, created_at FROM pipeline_run WHERE id = ?",
            (run_id,),
        ).fetchone()
        if run is None:
            raise ValueError(f"unknown run: {run_id}")
        rows = connection.execute(
            """
            SELECT w.stage, w.state, w.id, COUNT(a.id) AS attempts
            FROM work_item AS w
            LEFT JOIN stage_attempt AS a ON a.work_item_id = w.id
            GROUP BY w.id, w.stage, w.state
            ORDER BY w.stage, w.id
            """
        ).fetchall()
        stages: dict[str, int] = {}
        statuses: dict[str, int] = {}
        failures: list[str] = []
        retries = 0
        for row in rows:
            stages[row["stage"]] = stages.get(row["stage"], 0) + 1
            statuses[row["state"]] = statuses.get(row["state"], 0) + 1
            retries += max(0, row["attempts"] - 1)
            if row["state"] in {"FAILED", "ERROR"}:
                failures.append(row["id"])
        return RunSummary(
            run_id=run["id"], run_status=run["status"], workers=run["worker_count"],
            elapsed=None, stages=stages, statuses=statuses, retries=retries,
            queue_depth=statuses.get("PENDING", 0), failures=tuple(failures),
        )
    finally:
        connection.close()


def render_summary(summary: RunSummary) -> str:
    lines = [
        f"run {summary.run_id}: {summary.run_status}",
        f"workers: {summary.workers}  queue: {summary.queue_depth}  retries: {summary.retries}",
        "stages: " + (", ".join(f"{name}={count}" for name, count in summary.stages.items()) or "none"),
        "statuses: " + (", ".join(f"{name}={count}" for name, count in summary.statuses.items()) or "none"),
    ]
    if summary.failures:
        lines.append("failures: " + ", ".join(summary.failures))
    return "\n".join(lines)


__all__ = ["RunSummary", "render_summary", "summarize_run"]
