# Immutable catalog publication and quarantine

## Outcome

Publish only fully certified bundles, with atomic catalog visibility, provenance, use policy, and hash-specific quarantine.

## Implementation decisions

- A published bundle is addressed by normalized content hash and is immutable.
- SQLite is authoritative for catalog state; exports/catalog.json is a deterministic derived snapshot, not a second write model.
- Write and verify bundle files before committing catalog visibility; replace catalog JSON using temp file, fsync, and atomic rename.
- Evaluation and training eligibility are separate. Training use requires explicit source approval evidence; quarantine applies to one published hash.

## Acceptance

- Catalog entries link source ref/hash, normalized hash, profile/version, check evidence, allowed uses, and publication status.
- Interrupted publication never exposes a partial bundle; repeating publication is idempotent.
- Quarantine excludes the selected hash from new selection while preserving its history and source artifacts.
