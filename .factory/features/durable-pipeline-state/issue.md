---
end-state: "After an interruption, an operator can resume pending work while preserving completed evidence and exclusive ownership of live jobs."
status: DONE
executor_context: >-
  A finite CLI owns bounded asyncio workers. SQLite WAL records each run, task, stage attempt and transition so restart can reuse committed evidence.
execution:
  mode: personal_desktop_issue
  worktree: one per issue
  worker: one worker for the complete stack
  delivery: joint Graphite review
  report: .factory/runs/<run-id>/STACK_REPORT.md
stack:
- id: sqlite-schema
  end-state: "Reopening the database preserves task identity and attempt history, and duplicate work keys resolve to one work record."
  order: 1
  title: "[durable-pipeline-state][1/4] Create SQLite WAL schema and unique work keys"
  branch: durable-pipeline-state/sqlite-schema
  parent: main
  purpose: Create SQLite WAL schema and unique work keys.
  files:
  - src/arsenal/task_pipeline/state/sqlite.py
  - src/arsenal/task_pipeline/domain.py
  - tests/test_sqlite_schema.py
  verify:
  - Open a new and existing database and reject duplicate work keys.
  escalate: execution coordinator
  status: DONE
- id: checkpoints
  end-state: "A crash leaves either the previous stage or the completed stage with its evidence, so resume can trust the recorded state."
  implementation_note: >-
    Install any referenced filesystem artifact before committing the stage transition and its evidence together.
  order: 2
  title: "[durable-pipeline-state][2/4] Commit stage evidence and transitions in one SQLite transaction"
  branch: durable-pipeline-state/checkpoints
  parent: durable-pipeline-state/sqlite-schema
  purpose: Commit stage evidence and transitions in one SQLite transaction.
  files:
  - src/arsenal/task_pipeline/state/sqlite.py
  - src/arsenal/task_pipeline/application/ingest.py
  - tests/test_checkpoints.py
  verify:
  - Interrupt after inserting evidence but before commit. Reopen SQLite and confirm the stage is still pending and no new evidence row exists.
  escalate: execution coordinator
  status: PLANNED
- id: bounded-workers
  end-state: "A restarted CLI drains pending work up to the configured concurrency limit and skips committed stages."
  order: 3
  title: "[durable-pipeline-state][3/4] Drain pending work with a bounded asyncio pool and resume from checkpoints"
  branch: durable-pipeline-state/bounded-workers
  parent: durable-pipeline-state/checkpoints
  purpose: Drain pending work with a bounded asyncio pool and resume from checkpoints.
  files:
  - src/arsenal/task_pipeline/workers.py
  - src/arsenal/task_pipeline/application/ingest.py
  - src/arsenal/task_pipeline/cli.py
  - tests/test_bounded_workers.py
  verify:
  - Interrupt and restart ingestion, checking peak concurrency and completed work.
  escalate: execution coordinator
  status: PLANNED
- id: job-ownership
  end-state: "A second process is refused while a Harbor job has a live owner and can take ownership after that process exits."
  implementation_note: >-
    Keep the lock for the entire Harbor operation and confirm owner exit before recovery.
  order: 4
  title: "[durable-pipeline-state][4/4] Guard each local Harbor job directory against concurrent resume"
  branch: durable-pipeline-state/job-ownership
  parent: durable-pipeline-state/bounded-workers
  purpose: Guard each local Harbor job directory against concurrent resume.
  files:
  - src/arsenal/task_pipeline/state/ownership.py
  - src/arsenal/task_pipeline/workers.py
  - tests/test_job_ownership.py
  verify:
  - Reject a second live owner and recover after the first owner exits.
  escalate: execution coordinator
  status: PLANNED
---

# Implementation contract

## Scope

Implement durable run/task state, stage attempts, idempotency keys, ownership locking, and bounded worker scheduling. Do not add a service process, distributed queue, or multi-host lease protocol.

## Implementation

Use SQLite WAL with foreign keys and explicit schema migrations. Model current task state separately from append-only stage attempts/evidence. A transition transaction updates current state and inserts its history row together. Make worker count a config value (initial default 4, overrideable); record the value in each run. Use a per-job lock file with PID and run ID; stale-lock recovery requires confirming the process is gone.

## Dependency

source-ingestion-and-provenance

## Requirements

Run this issue through the `software_factory` personal Desktop issue flow. Dispatch once for the issue and let the worker use the installed Herdr Desktop, Herdr Core and Graphite skills for the complete stack.

## How to human verify

1. Open the issue’s visible Herdr Desktop tab and confirm the worker remains in one worktree while the Graphite branches advance.
2. Run `uv sync --locked --group test`.
3. Run the check for your review:
   - `sqlite-schema` → `uv run --locked pytest -q -rs tests/test_sqlite_schema.py`
   - `checkpoints` → `uv run --locked pytest -q -rs tests/test_checkpoints.py`
   - `bounded-workers` → `uv run --locked pytest -q -rs tests/test_bounded_workers.py`
   - `job-ownership` → `uv run --locked pytest -q -rs tests/test_job_ownership.py`
   - Full stack → `uv run --locked pytest -q -rs tests/test_sqlite_schema.py tests/test_checkpoints.py tests/test_bounded_workers.py tests/test_job_ownership.py`
4. Confirm all required checks passed and none were skipped.
