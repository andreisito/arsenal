# Harbor-native evaluation configuration export

## Outcome

Export a reproducible Harbor JobConfig for explicitly selected certified tasks and agents, leaving execution and result ingestion to Harbor.

## Implementation decisions

- Export only evaluation-eligible, non-quarantined published hashes.
- Use the pinned public Harbor JobConfig API and validate against the pinned Harbor version; do not hand-author private Harbor schema fields.
- Initial comparison agents are OpenCode and Mini-SWE-Agent; Harbor owns trial fanout and n_concurrent_trials.
- Arsenal writes config and provenance sidecar only. It does not launch model runs or ingest their results in V0.

## Acceptance

- The exported config identifies exact dataset/task refs, agents, Harbor environment, and concurrency.
- A sidecar maps the config to catalog snapshot, source refs, published hashes, and Arsenal config version.
- Selection rejects missing, training-only, or quarantined bundles before writing an export.
