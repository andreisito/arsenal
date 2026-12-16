# Generic Harbor task execution

## Outcome

An operator can execute one already-published, policy-eligible task through the
pinned Harbor runtime and retain a durable result linked to its immutable bundle
hash and catalog generation.

## Scope

- Resolve one selected catalog entry and validate its bundle before execution.
- Build the smallest native Harbor job/trial request supported by Harbor 0.28.0.
- Run it through an adapter with bounded timeout and durable status/result data.
- Preserve bundle hash, catalog generation, source provenance, and run identity.

## Non-goals

No scheduler, multi-agent matrix, remote object store, web UI, or result scoring
policy beyond recording Harbor's returned status and output.
