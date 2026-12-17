# Native Harbor task pipeline

An operator can prepare a pinned Harbor task, select its published hash, hand the native configuration to Harbor, and inspect the job's rewards and artifacts alongside the source revision and catalog generation.

ARSENAL owns source selection, normalization, certification policies, catalog eligibility and coordination. Harbor 0.28.0 owns Docker provisioning, the trial lifecycle, verifiers, evaluation jobs and execution artifacts. For the Harbor binary profile, certification requires a valid oracle reward of 1 and a valid nop reward of 0. Execution errors remain retryable evidence.

Repository evidence includes the pinned dependency in `pyproject.toml`, the feature-first layout on `main`, and active Graphite PRs #33, #8–11, #22–24 and #30–32. Those PRs supply the durable store, certification interface, publication policy and native export. This issue connects them and verifies the full workflow through both `harbor run` and ARSENAL submission.

The proposed operator platform starts with run inspection using Harbor's existing viewer and the catalog in SQLite. Catalog selection and launch can reuse the CLI's application functions once execution hardening is in place. OpenEnv becomes relevant to a concrete workload with interactive episodes or RL training. [Harbor quickstart](https://github.com/harbor-framework/docs/blob/main/quickstart.mdx), [OpenEnv documentation](https://huggingface.co/docs/openenv/index)

## Local workflow

Run `uv run arsenal sources` to find a pinned dataset and task ID. Prepare one task with `uv run arsenal prepare --dataset "$dataset" --task-id "$task_id" --workspace workspace`. The command prints the published object's path. Its final component is the hash used by `uv run arsenal export --catalog workspace/state.sqlite --hash "$hash" --agents agents.json`. The agents file holds a Harbor agent configuration array such as `[{"name":"oracle"},{"name":"nop"}]`.

Run `uv run arsenal submit "$export_dir/config.json" --catalog workspace/state.sqlite --jobs-dir workspace/jobs`. The run directory contains Harbor's job and trial artifacts and ARSENAL's provenance. Use `uv run harbor view workspace/jobs --jobs` to inspect the run. Older exports can be regenerated to add the config digest used by `arsenal submit`. Harbor can also execute the native config directly through `uv run harbor run -c "$export_dir/config.json"`.
