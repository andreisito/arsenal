# Profile-based deterministic certification

## Outcome

Certify tasks with explicit, reproducible deterministic checks; model quality and model API calls stay outside the gate.

## Implementation decisions

- Profiles live in config/profiles.yaml and are versioned inputs to the certification cache key.
- Run static Harbor lint and hygiene during ingestion; run profile-required Harbor nop/oracle checks only through an explicit certify command.
- Use Harbor’s pinned public Job/JobConfig API behind the Harbor adapter; keep CLI commands available for diagnostics.
- Evidence status is PASS, FAIL, or NOT_APPLICABLE. A required check must PASS; NOT_APPLICABLE is never treated as a pass.

## Acceptance

- Every result records check name, profile/version, Harbor version, command/API inputs, attempt, duration, exit/result, and artifact location.
- Changing the task hash, profile version, or Harbor version invalidates cached certification evidence.
- Certification makes zero model API calls and never launches OpenCode or Mini-SWE-Agent.
