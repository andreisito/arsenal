---
issue:
  key: arsenal#harbor-generic-execution
  title: Execute one published generic Harbor task and persist its result
  milestone: Generic Harbor execution
plan_item:
  parent: null
context:
  roadmap_sections:
  - Immutable catalog publication and quarantine
  selected_context:
  - .factory/features/harbor-generic-execution/feature.md
  - .factory/features/catalog-publication-and-quarantine/feature.md
  decision_refs: []
end-state: "A selected published bundle can run as one generic Harbor task and its result remains traceable to the immutable bundle and catalog generation."
executor_context: >-
  Treat SQLite catalog state as authoritative. Execute only a published,
  policy-eligible bundle whose content hash and generation are captured before
  launch. Use the pinned Harbor 0.28.0 API behind an adapter and persist
  completion or failure without exposing credentials in stored evidence.
execution:
  mode: personal_desktop_issue
  worktree: one per issue
  worker: one worker for the complete stack
  delivery: joint Graphite review
  report: .factory/runs/<run-id>/STACK_REPORT.md
stack:
- id: generic-run
  end-state: "An operator can run one selected published task through Harbor and inspect a durable provenance-linked result."
  order: 1
  title: "[harbor-generic-execution][1/1] Run one published task through Harbor and persist its result"
  branch: harbor-generic-execution/generic-run
  parent: main
  purpose: Add the minimum execution adapter and durable result record for one generic Harbor task.
  files:
  - src/arsenal/task_pipeline/execution.py
  - src/arsenal/task_pipeline/harbor/runtime.py
  - src/arsenal/task_pipeline/state/sqlite.py
  - src/arsenal/task_pipeline/cli.py
  - tests/test_generic_execution.py
  verify:
  - Run a fake Harbor adapter through the command path and persist PASS and FAIL results with bundle hash and generation.
  - Reject quarantined or missing hashes before launching Harbor.
  - Run `uv run --locked pytest -q -rs tests/test_generic_execution.py`.
  escalate: execution coordinator
  status: PLANNED
---

# Implementation contract

## Requirements

Use the existing catalog and SQLite conventions. The execution boundary must
validate selection before any Harbor call, capture a run ID, bundle hash,
catalog generation, source provenance, start/end timestamps, status, and
sanitized result payload. Make retries explicit and idempotent by run ID.

Do not add a scheduler, multi-task orchestration, credentials to evidence, or
an external dependency. Keep Harbor-specific calls behind the existing runtime
adapter so tests do not need Docker or network access.

## Acceptance

- A selected published hash runs through the Harbor adapter exactly once for a
  given run ID.
- Missing and quarantined hashes are rejected before adapter invocation.
- PASS and FAIL results survive a fresh SQLite connection and retain immutable
  hash, catalog generation, source identity, and run ID.
- The CLI exposes the operation with explicit database/catalog, hash, and task
  inputs.
- The declared focused test and the full existing suite pass.

## Dependency

catalog-publication-and-quarantine
---
