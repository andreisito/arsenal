---
end-state: "Consumers can select certified bundles by immutable hash and exclude defective versions while retaining their provenance and history."
executor_context: >-
  Publish only complete, certified bundles with their provenance and source permissions. SQLite owns catalog state and generation history. The JSON catalog is an atomically replaced snapshot of committed rows.
execution:
  mode: personal_desktop_issue
  worktree: one per issue
  worker: one worker for the complete stack
  delivery: joint Graphite review
  report: .factory/runs/<run-id>/STACK_REPORT.md
stack:
- id: catalog-policy
  end-state: "Selection can enforce each source's approved uses even when two sources supply identical bundle bytes."
  implementation_note: >-
    Two sources may supply identical bytes with different training permissions. Evaluate permission against the selected source.
  order: 1
  title: "[catalog-publication-and-quarantine][1/3] Record certified hashes and use permissions in SQLite"
  branch: catalog-publication-and-quarantine/catalog-policy
  parent: main
  purpose: Record certified hashes and use permissions in SQLite.
  files:
  - src/arsenal/task_pipeline/catalog.py
  - src/arsenal/task_pipeline/policy.py
  - tests/test_catalog_policy.py
  verify:
  - Reject incomplete evidence and training selection without recorded approval.
  escalate: execution coordinator
  status: PLANNED
- id: atomic-publication
  end-state: "Readers see a complete catalog snapshot, and retrying an interrupted publication restores the catalog without duplicating the bundle."
  implementation_note: >-
    Install the verified bundle before committing its visibility and generation together in SQLite.
  order: 2
  title: "[catalog-publication-and-quarantine][2/3] Publish verified bundles and derive an atomically replaced JSON catalog"
  branch: catalog-publication-and-quarantine/atomic-publication
  parent: catalog-publication-and-quarantine/catalog-policy
  purpose: Publish verified bundles and derive an atomically replaced JSON catalog.
  files:
  - src/arsenal/task_pipeline/publication.py
  - src/arsenal/task_pipeline/catalog.py
  - src/arsenal/task_pipeline/cli.py
  - tests/test_atomic_publication.py
  verify:
  - Interrupt publication and retry, checking all visible entries resolve to complete bundles.
  escalate: execution coordinator
  status: PLANNED
- id: quarantine
  end-state: "An operator can withdraw one defective hash from future selections and later reinstate it without affecting other versions."
  order: 3
  title: "[catalog-publication-and-quarantine][3/3] Record quarantine and reinstatement for one hash through Typer"
  branch: catalog-publication-and-quarantine/quarantine
  parent: catalog-publication-and-quarantine/atomic-publication
  purpose: Record quarantine and reinstatement for one hash through Typer.
  files:
  - src/arsenal/task_pipeline/catalog.py
  - src/arsenal/task_pipeline/cli.py
  - tests/test_quarantine.py
  verify:
  - Quarantine one version, check selection, then reinstate it and inspect history.
  escalate: execution coordinator
  status: PLANNED
---

# Implementation contract

## Scope

Implement catalog records, atomic publication, deterministic catalog export, use-policy filtering, and quarantine/reinstate operations. Do not create a web UI or external object-store dependency.

## Implementation

Require a CERTIFIED task and complete profile evidence before publication. Commit the catalog row and a catalog-generation record in one SQLite transaction. Export a sorted JSON snapshot to a temporary sibling file, fsync, then os.replace; regenerate from SQLite after a crash. Quarantine/reinstate operations append an actor, timestamp, reason, and target hash to catalog history.

## Dependency

deterministic-certification

## Requirements

Run this issue through the `software_factory` personal Desktop issue flow. Dispatch once for the issue and let the worker use the installed Herdr Desktop, Herdr Core and Graphite skills for the complete stack.

## How to human verify

1. Open the issue’s visible Herdr Desktop tab and confirm the worker remains in one worktree while the Graphite branches advance.
2. Run `uv sync --locked --group test`.
3. Run the check for your review:
   - `catalog-policy` → `uv run --locked pytest -q -rs tests/test_catalog_policy.py`
   - `atomic-publication` → `uv run --locked pytest -q -rs tests/test_atomic_publication.py`
   - `quarantine` → `uv run --locked pytest -q -rs tests/test_quarantine.py`
   - Full stack → `uv run --locked pytest -q -rs tests/test_catalog_policy.py tests/test_atomic_publication.py tests/test_quarantine.py`
4. Confirm all required checks passed and none were skipped.
