# Immutable task normalization and hygiene

## Outcome

Create a deterministic Harbor-compatible normalized bundle while preserving the exact source snapshot and every transformation record.

## Implementation decisions

- Never mutate the materialized source snapshot; write a separate normalized copy.
- Compute SHA-256 from sorted POSIX relative paths, file bytes, and executable mode; ignore mtime, owner, and host-specific metadata.
- Reject path traversal and unsafe links. Scan for .git content and configured secret patterns before a bundle can be published.
- Record each sanitation or file-property change with rule/version and before/after digest; never silently clean data.

## Acceptance

- Identical inputs normalize to identical hashes on repeated runs.
- Source and normalized trees remain separately addressable by digest.
- A hygiene violation blocks progression and reports the offending path/rule without copying secret values into logs.
