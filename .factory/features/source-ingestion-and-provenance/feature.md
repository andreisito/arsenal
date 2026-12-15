# Pinned Harbor source ingestion

## Outcome

Materialize selected Harbor Hub tasks with reproducible source identity, version pins, content digests, and allowed-use metadata.

## Implementation decisions

- Python 3.12+, uv, Typer, Pydantic, YAML source config; package code lives under src/arsenal/task_pipeline/.
- Implement a narrow SourceAdapter protocol: enumerate candidate refs, then materialize a candidate into a local Harbor task directory plus provenance.
- V0 sources: Terminal-Bench 2.1 and Terminal-Bench Science for evaluation; TaskTrove Stack-Bash v3 for ingestion-scale measurement only. Store immutable revisions; never resolve latest at run time.
- Use Harbor’s pinned public interfaces behind src/arsenal/task_pipeline/harbor/runtime.py. S1 must verify actual Hub and JobConfig behavior before the adapter is finalized.

## Acceptance

- Each candidate records provider, dataset, immutable revision, task ID, usage policy, and source SHA-256.
- A repeated materialization of the same ref and bytes returns the same source identity and does not duplicate a candidate.
- CLI supports source listing and bounded ingest; secrets and credentials are not stored in source config.
