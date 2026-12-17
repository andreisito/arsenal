---
end-state: "An operator can inspect one run, locate slow or failing stages across runs, and report measured warm-path throughput."
executor_context: >-
  Read detailed pipeline state from SQLite and emit aggregate OpenTelemetry metrics through the optional local monitoring stack. Measure warm catalog operations separately from Docker certification runs.
execution:
  mode: personal_desktop_issue
  worktree: one per issue
  worker: one worker for the complete stack
  delivery: joint Graphite review
  report: .factory/runs/<run-id>/STACK_REPORT.md
stack:
- id: cli-status
  end-state: "An operator can see where work is pending, completed or failing for a selected run from the terminal."
  order: 1
  title: Summarize SQLite run and stage records through Typer
  branch: operator-observability-and-benchmarks/cli-status
  parent: harbor-job-config-export/export-command
  purpose: Summarize SQLite run and stage records through Typer.
  files:
  - src/arsenal/task_pipeline/reporting.py
  - src/arsenal/task_pipeline/cli.py
  - tests/test_cli_status.py
  verify:
  - Inspect a fixture containing completed, retried and failed tasks.
  escalate: execution coordinator
  status: PLANNED
- id: telemetry-dependencies
  order: 2
  title: Lock the OpenTelemetry dependencies
  branch: codex/observability-dependencies
  parent: operator-observability-and-benchmarks/cli-status
  purpose: Review dependency installation separately from stage instrumentation.
  files:
  - pyproject.toml
  - uv.lock
  verify:
  - Run uv sync --locked --group test.
  escalate: execution coordinator
  status: DONE
- id: stage-telemetry
  end-state: "Each run emits stage timing and worker activity that monitoring tools can aggregate across tasks."
  implementation_note: >-
    Keep task identifiers out of metric labels and flush telemetry before the finite CLI exits.
  order: 3
  title: Emit OpenTelemetry stage spans, counters and duration histograms
  branch: operator-observability-and-benchmarks/stage-telemetry
  parent: codex/observability-dependencies
  purpose: Emit OpenTelemetry stage spans, counters and duration histograms.
  files:
  - src/arsenal/task_pipeline/telemetry.py
  - src/arsenal/task_pipeline/workers.py
  - tests/test_stage_telemetry.py
  verify:
  - Capture one run locally and inspect stage timing and metric label cardinality.
  escalate: execution coordinator
  status: PLANNED
- id: collector
  end-state: "The local monitoring profile routes metrics and traces and provisions a Grafana dashboard."
  order: 4
  title: Provision the local monitoring profile and Grafana dashboard
  branch: operator-observability-and-benchmarks/collector
  parent: operator-observability-and-benchmarks/stage-telemetry
  purpose: Route local traces and metrics and verify the provisioned dashboard in the same PR.
  files:
  - compose.yaml
  - observability/
  - tests/test_collector.py
  - tests/test_dashboard.py
  verify:
  - Start the profile and retrieve a known span and metric.
  - Open the provisioned dashboard and inspect panels after a fixture run.
  escalate: execution coordinator
  status: PLANNED
- id: warm-benchmark
  end-state: "An operator can reproduce a throughput measurement for 1,000 already-materialized tasks with the host, worker count and cache conditions recorded."
  implementation_note: >-
    Start timing with 1,000 tasks already materialized and record the cache state and worker count.
  order: 5
  title: Measure the warm catalog hashing path
  branch: operator-observability-and-benchmarks/warm-benchmark
  parent: main
  purpose: Measure the 1,000-task warm path and report host, worker count and cache conditions.
  files:
  - benchmarks/
  - pyproject.toml
  - tests/test_warm_benchmark.py
  verify:
  - Run the warm benchmark and report throughput separately from fresh certification.
  escalate: execution coordinator
  status: PLANNED
---

# Implementation contract

## Scope

Add operator status/report commands, stage telemetry, a reproducible local benchmark, and an optional observability profile. Do not expand into remote fleet monitoring or model-run dashboards.

## Implementation

Use low-cardinality counters/histograms for stage status, duration, throughput, retries, and worker utilization; include run/task identifiers only in logs/spans. Keep Compose services optional and local. The benchmark must disclose CPU, memory, storage, worker count, dataset size, warm/cold cache, and software versions.

## Dependency

harbor-job-config-export

## Requirements

Run this issue through the `software_factory` personal Desktop issue flow. Dispatch once for the issue and let the worker use the installed Herdr Desktop, Herdr Core and Graphite skills for the complete stack.

## How to human verify

1. Open the issue’s visible Herdr Desktop tab and confirm the worker remains in one worktree while the Graphite branches advance.
2. Run `uv sync --locked --group test`.
3. Run the check for your review:
   - `cli-status` → `uv run --locked pytest -q -rs tests/test_cli_status.py`
   - `stage-telemetry` → `uv run --locked pytest -q -rs tests/test_stage_telemetry.py`
   - `collector` → `uv run --locked pytest -q -rs tests/test_collector.py`
   - `dashboard` → `uv run --locked pytest -q -rs tests/test_dashboard.py`
   - `warm-benchmark` → `uv run --locked pytest -q -rs tests/test_warm_benchmark.py`
   - Full stack → `uv run --locked pytest -q -rs tests/test_cli_status.py tests/test_stage_telemetry.py tests/test_collector.py tests/test_dashboard.py tests/test_warm_benchmark.py`
4. Confirm all required checks passed and none were skipped.
