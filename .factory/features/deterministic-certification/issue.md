---
end-state: "An operator can determine which bundles passed their required checks and inspect the evidence for each decision."
executor_context: >-
  A versioned family profile specifies which checks a normalized task must pass. Ingest collects static evidence, and explicit certification runs deterministic checks through pinned Harbor and local Docker without model calls.
execution:
  mode: personal_desktop_issue
  worktree: one per issue
  worker: one worker for the complete stack
  delivery: joint Graphite review
  report: .factory/runs/<run-id>/STACK_REPORT.md
stack:
- id: profile-rules
  end-state: "A task qualifies for certification only when every check required by its family's versioned profile passes."
  implementation_note: >-
    A missing or inapplicable required check blocks certification.
  order: 1
  title: "[deterministic-certification][1/4] Validate versioned YAML profiles and derive certification from required checks"
  branch: deterministic-certification/profile-rules
  parent: durable-pipeline-state/job-ownership
  purpose: Validate versioned YAML profiles and derive certification from required checks.
  files:
  - src/arsenal/task_pipeline/profiles.py
  - config/profiles.yaml
  - tests/test_profile_rules.py
  verify:
  - Exercise passing, missing, failed and inapplicable required checks.
  escalate: execution coordinator
  status: PLANNED
- id: static-evidence
  end-state: "An operator can inspect why a candidate failed lint or hygiene during ingestion, even before a normalized bundle exists."
  implementation_note: >-
    Attach failures to source identity when a normalized hash does not yet exist.
  order: 2
  title: "[deterministic-certification][2/4] Collect static Harbor lint and hygiene evidence during ingest"
  branch: deterministic-certification/static-evidence
  parent: deterministic-certification/profile-rules
  purpose: Collect static Harbor lint and hygiene evidence during ingest.
  files:
  - src/arsenal/task_pipeline/harbor/runtime.py
  - src/arsenal/task_pipeline/application/ingest.py
  - src/arsenal/task_pipeline/certification.py
  - tests/test_static_evidence.py
  verify:
  - Ingest a malformed task and inspect its recorded diagnostics.
  escalate: execution coordinator
  status: PLANNED
- id: docker-checks
  end-state: "An operator can compare a fixture's observed nop and oracle rewards with its expected rewards and distinguish a failed run from a reward mismatch."
  implementation_note: >-
    Compare observed rewards with the fixture expectations and record runtime errors separately.
  order: 3
  title: "[deterministic-certification][3/4] Run profile-selected nop and oracle checks via pinned Harbor and local Docker"
  branch: deterministic-certification/docker-checks
  parent: deterministic-certification/static-evidence
  purpose: Run profile-selected nop and oracle checks via pinned Harbor and local Docker.
  files:
  - src/arsenal/task_pipeline/harbor/runtime.py
  - src/arsenal/task_pipeline/state/ownership.py
  - tests/test_docker_checks.py
  verify:
  - Run both checks on the fixture, inspect rewards and verify exclusive ownership.
  escalate: execution coordinator
  status: PLANNED
- id: certify-command
  end-state: "An operator can resume certification from matching evidence and rerun checks whose task, profile or Harbor version changed."
  implementation_note: >-
    Reuse evidence only for the same normalized digest, check, profile identity and version, and Harbor version.
  order: 4
  title: "[deterministic-certification][4/4] Expose Typer certify and reuse SQLite evidence for matching task, profile and runtime versions"
  branch: deterministic-certification/certify-command
  parent: deterministic-certification/docker-checks
  purpose: Expose Typer certify and reuse SQLite evidence for matching task, profile and runtime versions.
  files:
  - src/arsenal/task_pipeline/cli.py
  - src/arsenal/task_pipeline/certification.py
  - src/arsenal/task_pipeline/state/sqlite.py
  - tests/test_certify_command.py
  verify:
  - Repeat certification, change the profile version and confirm only valid evidence is reused.
  escalate: execution coordinator
  status: PLANNED
---

# Implementation contract

## Scope

Implement profile selection, deterministic check execution, cached evidence, and the certify CLI operation. Resolve exact Harbor invocation details in the source-ingestion feature before relying on them.

## Implementation

Define required check IDs per task family in YAML; Pydantic rejects unknown IDs and profiles without versions. The certifier executes checks through an interface returning structured evidence, persists each attempt before advancing, and derives CERTIFIED only when all required checks pass. Failed agent outcomes are not a retry signal because model-agent runs are not part of this feature.

## Dependency

task-normalization

## Requirements

Run this issue through the `software_factory` personal Desktop issue flow. Dispatch once for the issue and let the worker use the installed Herdr Desktop, Herdr Core and Graphite skills for the complete stack.

## How to human verify

1. Open the issue’s visible Herdr Desktop tab and confirm the worker remains in one worktree while the Graphite branches advance.
2. Run `uv sync --locked --group test`.
3. For container checks, start Docker and run `docker info`.
4. Run the check for your review:
   - `profile-rules` → `uv run --locked pytest -q -rs tests/test_profile_rules.py`
   - `static-evidence` → `uv run --locked pytest -q -rs tests/test_static_evidence.py`
   - `docker-checks` → `uv run --locked pytest -q -rs tests/test_docker_checks.py`
   - `certify-command` → `uv run --locked pytest -q -rs tests/test_certify_command.py`
   - Full stack → `uv run --locked pytest -q -rs tests/test_profile_rules.py tests/test_static_evidence.py tests/test_docker_checks.py tests/test_certify_command.py`
5. Confirm all required checks passed and none were skipped.
