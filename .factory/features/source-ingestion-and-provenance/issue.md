---
end-state: "An operator can turn a pinned Hub task into a repeatable local snapshot and trace its bytes back to the source revision."
status: DONE
executor_context: >-
  Use the pinned Harbor client to turn versioned Hub references into local task snapshots with a source digest and use policy. Terminal-Bench 2.1 and Science supply evaluation tasks. TaskTrove Stack-Bash is for ingest measurements only.
execution:
  mode: personal_desktop_issue
  worktree: one per issue
  worker: one worker for the complete stack
  delivery: joint Graphite review
  report: .factory/runs/<run-id>/STACK_REPORT.md
stack:
- id: package-cli
  end-state: "A fresh checkout can install Arsenal from the lockfile and launch its CLI with the same Harbor version as the developer."
  order: 1
  title: "[source-ingestion-and-provenance][1/4] Bootstrap Python, uv and the Typer command with pinned Harbor"
  branch: source-ingestion-and-provenance/package-cli
  parent: main
  purpose: Bootstrap Python, uv and the Typer command with pinned Harbor.
  files:
  - pyproject.toml
  - uv.lock
  - src/arsenal/task_pipeline/cli.py
  - tests/test_package_cli.py
  verify:
  - Install from lock and inspect CLI help and Harbor version.
  escalate: execution coordinator
  status: DONE
- id: source-refs
  end-state: "Invalid or floating source references fail configuration validation before a download starts."
  implementation_note: >-
    Preserve provider, dataset, revision and task ID when interpreting use policy.
  order: 2
  title: "[source-ingestion-and-provenance][2/4] Parse pinned source references and use policies with Pydantic"
  branch: source-ingestion-and-provenance/source-refs
  parent: source-ingestion-and-provenance/package-cli
  purpose: Parse pinned source references and use policies with Pydantic.
  files:
  - src/arsenal/task_pipeline/domain.py
  - src/arsenal/task_pipeline/source_ingestion/protocol.py
  - config/sources.yaml
  - tests/test_source_refs.py
  verify:
  - Reject a floating version and distinguish evaluation sources from the scale fixture.
  escalate: execution coordinator
  status: DONE
- id: hub-discovery
  end-state: "An operator can list candidate task IDs with their source revisions and allowed uses before downloading them."
  order: 3
  title: "[source-ingestion-and-provenance][3/4] List selected datasets through the pinned Harbor adapter and CLI"
  branch: source-ingestion-and-provenance/hub-discovery
  parent: source-ingestion-and-provenance/source-refs
  purpose: List selected datasets through the pinned Harbor adapter and CLI.
  files:
  - src/arsenal/task_pipeline/source_ingestion/harbor_hub.py
  - src/arsenal/task_pipeline/harbor/runtime.py
  - src/arsenal/task_pipeline/cli.py
  - tests/test_hub_discovery.py
  verify:
  - Resolve the three configured sources to immutable refs.
  escalate: execution coordinator
  status: DONE
- id: materialize
  end-state: "An operator can stage a task twice and compare the resulting bytes and provenance manifests to confirm reproducibility."
  implementation_note: >-
    Keep the provenance manifest beside the staged tree so its bytes cannot change the source digest.
  order: 4
  title: "[source-ingestion-and-provenance][4/4] Stage a Harbor task and record its digest and provenance in a JSON manifest"
  branch: source-ingestion-and-provenance/materialize
  parent: source-ingestion-and-provenance/hub-discovery
  purpose: Stage a Harbor task and record its digest and provenance in a JSON manifest.
  files:
  - src/arsenal/task_pipeline/source_ingestion/harbor_hub.py
  - src/arsenal/task_pipeline/cli.py
  - tests/fixtures/harbor/
  - tests/test_materialize.py
  verify:
  - Materialize a fixture twice and compare manifests and staged bytes.
  escalate: execution coordinator
  status: DONE
---

# Implementation contract

## Scope

Establish the runnable Python package, pin the Harbor dependency and exact Hub refs, and implement the first Hub adapter. Create a small local Harbor fixture under tests/fixtures/ so the contract is verifiable without network access.

## Implementation

Use pyproject.toml with Python >=3.12, uv lockfile, Typer entry point, Pydantic settings/domain validation, and YAML source definitions. The adapter returns CandidateRef and MaterializedTask records; it does not own lifecycle state or certification. Persist exact source ref and content digest in a source-manifest JSON record alongside the staged task directory.

## Dependency

None. This is the bootstrap feature.

## Requirements

Run this issue through the `software_factory` personal Desktop issue flow. Dispatch once for the issue and let the worker use the installed Herdr Desktop, Herdr Core and Graphite skills for the complete stack.

## How to human verify

1. Open the issue’s visible Herdr Desktop tab and confirm the worker remains in one worktree while the Graphite branches advance.
2. Run `uv sync --locked --group test`.
3. Run the check for your review:
   - `package-cli` → `uv run --locked pytest -q -rs tests/test_package_cli.py`
   - `source-refs` → `uv run --locked pytest -q -rs tests/test_source_refs.py`
   - `hub-discovery` → `uv run --locked pytest -q -rs tests/test_hub_discovery.py`
   - `materialize` → `uv run --locked pytest -q -rs tests/test_materialize.py`
   - Full stack → `uv run --locked pytest -q -rs tests/test_package_cli.py tests/test_source_refs.py tests/test_hub_discovery.py tests/test_materialize.py`
4. For live Hub discovery, run `uv run --locked arsenal sources --config config/sources.yaml` and confirm Stack-Bash shows `ingestion-scale`.
5. Confirm all required checks passed and none were skipped.
