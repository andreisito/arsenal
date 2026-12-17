---
end-state: "A downstream operator receives a Harbor-ready evaluation config and can trace every selected task to its published hash."
executor_context: >-
  Turn eligible published hashes and a selected agent matrix into a native config validated by the pinned Harbor JobConfig API. Export the config and its provenance for downstream execution.
execution:
  mode: personal_desktop_issue
  worktree: one per issue
  worker: one worker for the complete stack
  delivery: joint Graphite review
  report: .factory/runs/<run-id>/STACK_REPORT.md
stack:
- id: matrix-selection
  end-state: "A caller can resolve an evaluation request against one catalog generation and detect an ineligible task before an export is written."
  implementation_note: >-
    Read the generation, source references, eligible hashes and published paths in one SQLite read transaction.
  order: 1
  title: "[harbor-job-config-export][1/3] Resolve eligible hashes and agent selections against one SQLite catalog snapshot"
  branch: harbor-job-config-export/matrix-selection
  parent: catalog-publication-and-quarantine/quarantine
  purpose: Resolve eligible hashes and agent selections against one SQLite catalog snapshot.
  files:
  - src/arsenal/task_pipeline/job_config.py
  - src/arsenal/task_pipeline/catalog.py
  - tests/test_matrix_selection.py
  verify:
  - Reject unknown or quarantined hashes and preserve the requested matrix.
  escalate: execution coordinator
  status: PLANNED
- id: native-config
  end-state: "Harbor can parse the selected task and agent matrix with its requested environment and concurrency before any trial is launched."
  order: 2
  title: "[harbor-job-config-export][2/3] Build and validate the matrix with the pinned Harbor JobConfig API"
  branch: harbor-job-config-export/native-config
  parent: harbor-job-config-export/matrix-selection
  purpose: Build and validate the matrix with the pinned Harbor JobConfig API.
  files:
  - src/arsenal/task_pipeline/job_config.py
  - src/arsenal/task_pipeline/harbor/runtime.py
  - tests/test_native_config.py
  verify:
  - Round-trip the two-agent matrix and concurrency through the pinned schema.
  escalate: execution coordinator
  status: PLANNED
- id: export-command
  end-state: "An operator can hand off a saved config and provenance sidecar together and reproduce the export from the same inputs."
  implementation_note: >-
    Include every output-affecting setting in export identity and expose config and sidecar together.
  order: 3
  title: "[harbor-job-config-export][3/3] Write native config and provenance sidecar together through the Typer export command"
  branch: harbor-job-config-export/export-command
  parent: harbor-job-config-export/native-config
  purpose: Write native config and provenance sidecar together through the Typer export command.
  files:
  - src/arsenal/task_pipeline/cli.py
  - src/arsenal/task_pipeline/job_config.py
  - tests/test_export_command.py
  verify:
  - Repeat an export and resolve every sidecar hash to the selected catalog snapshot.
  escalate: execution coordinator
  status: PLANNED
---

# Implementation contract

## Scope

Implement selection validation, native JobConfig construction, and provenance-linked export. Keep Harbor as the execution system; no agent launch, scheduler, or result ingestion.

## Implementation

Construct JobConfig through the public Harbor Python model/API behind the adapter. Persist the exact serialized config and sidecar under exports/jobs/<export-id>/. Make export IDs deterministic from selected catalog snapshot, task hashes, agent matrix, and concurrency; do not include credentials.

## Dependency

catalog-publication-and-quarantine

## Requirements

Run this issue through the `software_factory` personal Desktop issue flow. Dispatch once for the issue and let the worker use the installed Herdr Desktop, Herdr Core and Graphite skills for the complete stack.

## How to human verify

1. Open the issue’s visible Herdr Desktop tab and confirm the worker remains in one worktree while the Graphite branches advance.
2. Run `uv sync --locked --group test`.
3. Run the check for your review:
   - `matrix-selection` → `uv run --locked pytest -q -rs tests/test_matrix_selection.py`
   - `native-config` → `uv run --locked pytest -q -rs tests/test_native_config.py`
   - `export-command` → `uv run --locked pytest -q -rs tests/test_export_command.py`
   - Full stack → `uv run --locked pytest -q -rs tests/test_matrix_selection.py tests/test_native_config.py tests/test_export_command.py`
4. Confirm all required checks passed and none were skipped.
