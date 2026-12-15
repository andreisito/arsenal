# Arsenal — Stage 1: Task Pipeline

## Purpose

Turn pinned Harbor task sources into normalized, deterministically checked, immutable task bundles that can be selected and exported as native Harbor evaluation configs. Harbor remains responsible for task execution and agent evaluation.

## Stage 1 features

1. Ingest pinned Harbor sources and preserve provenance.
2. Persist pipeline state and resume interrupted work.
3. Normalize and sanitize task bundles without changing source snapshots.
4. Certify tasks with versioned deterministic profiles.
5. Publish an immutable catalog with hash-specific quarantine.
6. Export Harbor-native evaluation configurations.
7. Report pipeline status, telemetry, and measured scale.

## Stack decisions

The milestone’s `required_stack` in [roadmap.yaml](roadmap.yaml) defines the implementation choices every PR inherits. Feature-level `likely_tech` highlights the tools relevant to that feature. Propose a change to the milestone contract before substituting a technology.

The V0 is a finite local CLI with bounded workers. Hub tasks are evaluation-only unless source permissions explicitly allow training. Certification makes no model API calls. Task Pipeline exports Harbor jobs but does not launch model agents. Synthetic generation, private enterprise data, a hosted control plane, and RL optimization are later milestones.

## PR review size

Start each feature after its roadmap dependencies land. Follow the repository’s [executor conventions](../AGENTS.md) for PR titles and review size.

## Executor handoff

Write each constraint once at the narrowest scope where it applies. Each feature issue requires one top-level `executor_context` covering its shared input, output and invariants in a few sentences. Write each PR title as an action: a verb and a concrete result. Use `verify` to describe an observable completion check. The factory schema requires `purpose` in the source plan; the worker brief omits it. Add an optional `implementation_note` to a PR only when omitting it could lead to an incorrect implementation despite meeting the title and completion check.

Use the personal Desktop issue flow from the `software_factory` execution workflow. One issue gets one linked worktree, one visible Herdr Desktop tab, one worker and one Graphite stack. Each stack item remains a separate reviewable branch and PR in that same worktree.

Setup and cleanup are coordinator-owned. The worker receives the issue contract once, uses the installed Herdr Desktop, Herdr Core and Graphite skills, and reports a human-readable result at `.factory/runs/<run-id>/STACK_REPORT.md`. The coordinator reads that report from its own tab and reconciles cleanup only after every PR in the issue has landed.

Do not create a pane or worktree per PR. Runtime manifests and reports live under ignored `.factory/runs/` and do not belong in feature artifacts or product commits.
