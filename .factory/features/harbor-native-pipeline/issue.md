---
issue:
  key: arsenal#harbor-native-pipeline
  title: Complete the Harbor task pipeline and verify the native execution boundary
  milestone: stage1-task-pipeline
end-state: A pinned dataset task can be prepared, published, exported and executed through Harbor with inspectable trial rewards and durable provenance.
executor_context: >-
  Work above the restored durable, certification, catalog and JobConfig PRs.
  Keep Harbor's native trial and job artifacts, use SQLite and the content store
  for ARSENAL state, and keep the current Harbor pin.
stack:
- id: source-materialization
  order: 1
  title: Materialize pinned source tasks with Harbor
  branch: codex/harbor-source-materialization
  parent: harbor-job-config-export/export-command
  purpose: Resolve Git and package descriptors to local task bytes before hygiene and staging.
  files:
  - src/arsenal/task_pipeline/harbor/runtime.py
  - src/arsenal/task_pipeline/source_ingestion/harbor_hub.py
  - tests/task_pipeline/source_ingestion/test_materialize.py
  verify:
  - uv run --locked --group test pytest -q tests/task_pipeline/source_ingestion/test_materialize.py
  escalate: execution coordinator
  status: DONE
- id: durable-source-identity
  order: 2
  title: Keep distinct durable sources for identical bytes
  branch: codex/harbor-state-provenance
  parent: codex/harbor-source-materialization
  purpose: Migrate older state files so content deduplication preserves each source's provenance.
  files:
  - src/arsenal/task_pipeline/state/sqlite.py
  - tests/test_sqlite_schema.py
  verify:
  - uv run --locked --group test pytest -q tests/test_sqlite_schema.py tests/test_checkpoints.py tests/test_resume_ingest.py
  escalate: execution coordinator
  status: DONE
- id: prepare-task
  order: 3
  title: Prepare and publish a certified Harbor task
  branch: codex/harbor-prepare-task
  parent: codex/harbor-state-provenance
  purpose: Expose the existing preparation stages as one local workflow.
  files:
  - src/arsenal/task_pipeline/application/prepare.py
  - src/arsenal/task_pipeline/cli.py
  - tests/test_prepare.py
  verify:
  - uv run --locked --group test pytest -q tests/test_prepare.py tests/test_atomic_publication.py
  escalate: execution coordinator
  status: DONE
- id: job-ownership
  order: 4
  title: Use one process lock for a local Harbor job
  branch: codex/harbor-job-ownership
  parent: codex/harbor-prepare-task
  purpose: Hold an OS lock for the lifetime of the local job owner and allow recovery after process exit.
  files:
  - src/arsenal/task_pipeline/state/ownership.py
  - tests/test_job_ownership.py
  verify:
  - uv run --locked --group test pytest -q tests/test_job_ownership.py
  escalate: execution coordinator
  status: DONE
- id: submit-export
  order: 5
  title: Submit an eligible native JobConfig to Harbor
  branch: codex/harbor-submit-export
  parent: codex/harbor-job-ownership
  purpose: Launch the exported job after confirming current eligibility and retain its input provenance with Harbor's results.
  files:
  - src/arsenal/task_pipeline/harbor/submission.py
  - src/arsenal/task_pipeline/job_config.py
  - src/arsenal/task_pipeline/cli.py
  - tests/test_harbor_submission.py
  verify:
  - uv run --locked --group test pytest -q tests/test_harbor_submission.py tests/test_export_command.py
  escalate: execution coordinator
  status: DONE
- id: docker-smoke
  order: 6
  title: Verify native Harbor exports with Docker
  branch: codex/harbor-docker-smoke
  parent: codex/harbor-submit-export
  purpose: Run the public commands against a small Harbor dataset and inspect real rewards and artifacts.
  files:
  - tests/fixtures/harbor-smoke
  - tests/test_harbor_docker_smoke.py
  verify:
  - ARSENAL_DOCKER_SMOKE=1 uv run --locked --group test pytest -q tests/test_harbor_docker_smoke.py
  escalate: execution coordinator
  status: DONE
- id: source-pins
  order: 7
  title: Pin the configured datasets to Harbor Hub content
  branch: codex/harbor-source-pins
  parent: codex/harbor-docker-smoke
  purpose: Use the published package names and immutable digests for the three existing sources.
  files:
  - config/sources.yaml
  - tests/task_pipeline/source_ingestion
  verify:
  - uv run --locked --group test pytest -q tests/task_pipeline/source_ingestion
  - Enumerate all three pinned datasets through Harbor 0.28.0 and check counts of 89, 72 and 9384 before any task launch.
  escalate: execution coordinator
  status: DONE
- id: acceptance-contract
  order: 8
  title: Record the native pipeline acceptance contracts
  branch: codex/harbor-acceptance-contract
  parent: codex/harbor-source-pins
  purpose: Describe the verified P1 workflow and its acceptance checks.
  files:
  - .factory/features/harbor-native-pipeline
  verify:
  - Parse the feature issue and check its declared branch parents.
  escalate: execution coordinator
  status: DONE
- id: roadmap
  order: 9
  title: Update the operator platform roadmap and PR sequence
  branch: codex/harbor-platform-roadmap
  parent: codex/harbor-acceptance-contract
  purpose: Record the operator decisions and gates for P2 and align the affected issue plans with their PRs.
  files:
  - .factory/BRIEF.md
  - .factory/roadmap.yaml
  - .factory/features
  verify:
  - Parse the updated roadmap and verify the issue stack parent declarations.
  escalate: execution coordinator
  status: DONE
---

## Function contracts

- `HarborRuntime.materialize_task_config(task: TaskConfig) -> Path` delegates descriptor resolution to Harbor and returns its materialized directory. The source adapter validates that directory before staging it.
- `SQLiteState.initialize() -> None` opens or upgrades an existing file while retaining task IDs, attempts and foreign-key references. Equal source hashes from distinct pinned source references can coexist.
- `prepare_task(adapter: HarborHubAdapter, candidate: CandidateRef, workspace: Path, profile: Profile) -> Path` returns the published content object after every selected check passes. An execution error leaves retryable evidence and no eligible catalog row.
- `own_job(job_directory: Path, run_id: str) -> Iterator[None]` holds one nonblocking, process-scoped file lock across the context. A second caller raises `OwnershipError`. Process exit releases the lock.
- `submit_export(config_path: Path, catalog: Catalog, jobs_dir: Path, run_id: UUID) -> JobResult` validates the native config and matching export provenance, rechecks the catalog and bundle bytes, launches through `Job.create` and `Job.run`, and leaves native artifacts alongside run provenance.

## Acceptance

The focused tests cover pinned Git source materialization, preservation of pre-migration attempts, error retry and publication eligibility, exclusion of simultaneous job owners, and rejection of changed or quarantined input. The Docker smoke test must pass through both direct Harbor CLI consumption and the submission adapter. Both executions must produce an oracle reward of 1, a nop reward of 0, and native job and verifier artifacts. A verifier that exits without writing a reward produces error evidence with a native trial artifact.

<!-- verification-report:v1 -->
```yaml
status: VERIFIED
issue_item: docker-smoke
failed_commands: []
evidence:
  - "Harbor 0.28.0 with Docker 29.8.2 on the write-greeting dataset produced oracle reward 1 and nop reward 0 in certification, in harbor run -c, and through arsenal submit."
  - "Both job directories contain native lock and result files, per-trial verifier output, and the oracle's greeting artifact."
  - "The verifier failure run retained a native trial result with an exception and no valid reward."
  - "Separate live checks resolved all configured Hub datasets and staged both a pinned upstream Git example and a pinned public Hub package."
retry:
  instructions: []
  resubmit_as: DONE
```
<!-- /verification-report:v1 -->
