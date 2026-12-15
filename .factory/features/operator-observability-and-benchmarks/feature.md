# Pipeline operations, telemetry, and scale evidence

## Outcome

Give the local operator actionable CLI status and aggregate observability, and measure the actual single-host limits.

## Implementation decisions

- Typer CLI commands call application services; no HTTP server or custom web app in V0.
- Instrument with OpenTelemetry API/SDK. Optional Docker Compose starts Collector, Prometheus, Tempo, and Grafana.
- Grafana shows aggregate pipeline health; SQLite and Harbor artifacts remain detailed records; Harbor viewer is for individual Harbor jobs/trials.
- Do not put task hashes, source IDs, or run IDs in metric labels; retain them in structured logs and durable records.

## Acceptance

- CLI reports run/task counts by stage and status, retries, cache skips, queue depth, workers, elapsed time, and failures.
- The warm-path benchmark indexes/deduplicates/catalogs 1,000 already-materialized tasks and records host/config, elapsed time, throughput, and p50/p95 when sample size permits.
- Fresh certification and model evaluation are measured separately; no seconds-to-minutes claim is made for either.
