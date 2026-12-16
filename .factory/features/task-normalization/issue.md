---
end-state: "A source snapshot can yield a repeatable, hygiene-checked Harbor bundle with a record of how its contents changed."
status: DONE
executor_context: >-
  Preserve the original snapshot and produce a separate Harbor tree identified by SHA-256. Check paths and file hygiene before copying, and record each allowed transformation.
execution:
  mode: personal_desktop_issue
  worktree: one per issue
  worker: one worker for the complete stack
  delivery: joint Graphite review
  report: .factory/runs/<run-id>/STACK_REPORT.md
stack:
- id: tree-manifest
  end-state: "Two copies of a task with the same paths, executable bits and bytes get the same digest despite different timestamps."
  implementation_note: >-
    Frame paths, executable bits and file bytes unambiguously and pin the encoding with a golden fixture.
  order: 1
  title: "[task-normalization][1/3] Hash sorted paths, modes and file bytes with SHA-256"
  branch: task-normalization/tree-manifest
  parent: main
  purpose: Hash sorted paths, modes and file bytes with SHA-256.
  files:
  - src/arsenal/task_pipeline/sources/harbor_hub.py
  - src/arsenal/task_pipeline/normalization/tree_manifest.py
  - tests/task_pipeline/normalization/test_tree_manifest.py
  verify:
  - Vary traversal order and timestamps, then change an executable bit and compare hashes.
  escalate: execution coordinator
  status: DONE
- id: hygiene
  end-state: "Unsafe paths and configured leak patterns block copying, and diagnostics identify the offending entry without exposing matched secrets."
  implementation_note: >-
    Report the offending path and rule while masking matched secret values.
  order: 2
  title: "[task-normalization][2/3] Check task paths, links and secret patterns before copying files"
  branch: task-normalization/hygiene
  parent: task-normalization/tree-manifest
  purpose: Check task paths, links and secret patterns before copying files.
  files:
  - src/arsenal/task_pipeline/normalization/hygiene.py
  - tests/fixtures/hygiene/
  - tests/task_pipeline/normalization/test_hygiene.py
  verify:
  - Reject unsafe fixture paths and verify diagnostics omit secret values.
  escalate: execution coordinator
  status: DONE
- id: normalized-tree
  end-state: "Consumers can open a complete normalized tree by digest and trace each allowed change back to the untouched source."
  order: 3
  title: "[task-normalization][3/3] Apply allowed transforms to a staged copy and install the complete tree by hash"
  branch: task-normalization/normalized-tree
  parent: task-normalization/hygiene
  purpose: Apply allowed transforms to a staged copy and install the complete tree by hash.
  files:
  - src/arsenal/task_pipeline/normalization/normalization.py
  - src/arsenal/task_pipeline/storage/content_store.py
  - src/arsenal/task_pipeline/application/ingest.py
  - tests/task_pipeline/normalization/test_normalized_tree.py
  verify:
  - Compare repeated normalized digests, source bytes and transformation records.
  escalate: execution coordinator
  status: DONE
---

# Implementation contract

## Scope

Implement deterministic hashing, safe copy/normalization, local content-addressed storage, and hygiene evidence. Keep source bytes immutable and avoid broad archive/container conversion.

## Implementation

Store blobs/trees beneath data/objects/sha256/<first-two>/<digest>/ and write a manifest containing relative path, size, mode, and file digest. Publish a normalized tree only after the complete manifest is written and verified. Use allowlisted transformations from the selected task-family profile.

## Dependency

durable-pipeline-state

## Requirements

Run this issue through the `software_factory` personal Desktop issue flow. Dispatch once for the issue and let the worker use the installed Herdr Desktop, Herdr Core and Graphite skills for the complete stack.

## How to human verify

1. Open the issue’s visible Herdr Desktop tab and confirm the worker remains in one worktree while the Graphite branches advance.
2. Run `uv sync --locked --group test`.
3. Run the check for your review:
   - `tree-manifest` → `uv run --locked pytest -q -rs tests/task_pipeline/normalization/test_tree_manifest.py`
   - `hygiene` → `uv run --locked pytest -q -rs tests/task_pipeline/normalization/test_hygiene.py`
   - `normalized-tree` → `uv run --locked pytest -q -rs tests/task_pipeline/normalization/test_normalized_tree.py`
   - Full stack → `uv run --locked pytest -q -rs tests/task_pipeline/normalization/test_tree_manifest.py tests/task_pipeline/normalization/test_hygiene.py tests/task_pipeline/normalization/test_normalized_tree.py`
4. Confirm all required checks passed and none were skipped.
