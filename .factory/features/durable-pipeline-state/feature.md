# Durable task lifecycle and resume

## Outcome

Persist pipeline progress so reruns are idempotent and interrupted work resumes from its last completed stage.

## Implementation decisions

- SQLite WAL is the V0 metadata store; local filesystem content-addressed directories hold task bytes.
- Arsenal is a finite CLI process with a configurable bounded asyncio worker pool; there is no always-on daemon or Redis queue.
- Use one SQLite connection per worker for reads and serialize writes through a small writer boundary; wrap state transitions in short transactions.
- A Harbor job directory has an exclusive local ownership lock. Never resume it until the prior process has exited.

## Acceptance

- Persist pipeline_run, task, stage_attempt, and transition history records with stable IDs and timestamps.
- Enforce unique source identity and unique (task hash, stage, implementation/profile version) work keys.
- A forced process exit after any completed stage resumes without repeating completed evidence or losing it.
