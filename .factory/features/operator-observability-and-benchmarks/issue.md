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
  title: "[operator-observability-and-benchmarks][1/5] Summarize SQLite run and stage records through Typer"
  branch: operator-observability-and-benchmarks/cli-status
  parent: main
  purpose: Summarize SQLite run and stage records through Typer.
  files:
  - src/arsenal/task_pipeline/reporting.py
  - src/arsenal/task_pipeline/cli.py
  - tests/test_cli_status.py
  verify:
  - Inspect a fixture containing completed, retried and failed tasks.
  escalate: execution coordinator
  status: PLANNED
- id: stage-telemetry
  end-state: "Each run emits stage timing and worker activity that monitoring tools can aggregate across tasks."
  implementation_note: >-
    Keep task identifiers out of metric labels and flush telemetry before the finite CLI exits.
  order: 2
  title: "[operator-observability-and-benchmarks][2/5] Emit OpenTelemetry stage spans, counters and duration histograms"
  branch: operator-observability-and-benchmarks/stage-telemetry
  parent: operator-observability-and-benchmarks/cli-status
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
  end-state: "Starting the local monitoring profile makes emitted metrics queryable in Prometheus and traces retrievable from Tempo."
  order: 3
  title: "[operator-observability-and-benchmarks][3/5] Route local traces to Tempo and metrics to Prometheus with an optional Compose profile"
  branch: operator-observability-and-benchmarks/collector
  parent: operator-observability-and-benchmarks/stage-telemetry
  purpose: Route local traces to Tempo and metrics to Prometheus with an optional Compose profile.
  files:
  - compose.yaml
  - observability/
  - tests/test_collector.py
  verify:
  - Start the profile and retrieve a known span and metric.
  escalate: execution coordinator
  status: PLANNED
- id: dashboard
  end-state: "An operator can spot a growing queue, rising stage latency or failures in Grafana after a fixture run."
  order: 4
  title: "[operator-observability-and-benchmarks][4/5] Provision a Grafana dashboard for throughput, queues, workers, errors and latency"
  branch: operator-observability-and-benchmarks/dashboard
  parent: operator-observability-and-benchmarks/collector
  purpose: Provision a Grafana dashboard for throughput, queues, workers, errors and latency.
  files:
  - observability/grafana/
  - compose.yaml
  - tests/test_dashboard.py
  verify:
  - Open the provisioned dashboard and inspect panels after a fixture run.
  escalate: execution coordinator
  status: PLANNED
- id: warm-benchmark
  end-state: "An operator can reproduce a throughput measurement for 1,000 already-materialized tasks with the host, worker count and cache conditions recorded."
  implementation_note: >-
    Start timing with 1,000 tasks already materialized and record the cache state and worker count.
  order: 5
  title: "[operator-observability-and-benchmarks][5/5] Measure the 1,000-task warm path and report host, worker count and cache conditions"
  branch: operator-observability-and-benchmarks/warm-benchmark
  parent: operator-observability-and-benchmarks/dashboard
  purpose: Measure the 1,000-task warm path and report host, worker count and cache conditions.
  files:
  - benchmarks/
  - src/arsenal/task_pipeline/reporting.py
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
