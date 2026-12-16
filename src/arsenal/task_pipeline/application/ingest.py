import json
import tempfile
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path

from arsenal.task_pipeline.normalization.hygiene import validate_task
from arsenal.task_pipeline.normalization.normalization import NormalizedTree, normalize_tree
from arsenal.task_pipeline.storage.content_store import ContentStore
from arsenal.task_pipeline.state.sqlite import SQLiteState
from arsenal.task_pipeline.workers import BoundedWorkerPool


def ingest_task(
    source: Path,
    store_root: Path,
    task_id: str,
    leak_patterns: dict[str, str] | None = None,
    transforms=(),
) -> Path:
    """Validate, normalize, manifest, verify, and publish one task tree."""
    validate_task(source, task_id, leak_patterns or {})
    store = ContentStore(store_root)
    store_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=store_root) as temporary:
        normalized = normalize_tree(source, Path(temporary) / "tree", transforms)
        manifest = _manifest(normalized)
        return store.put_tree(normalized.path, manifest)


def _manifest(tree: NormalizedTree) -> dict:
    return {
        "source_sha256": tree.source_sha256,
        "tree_sha256": tree.tree_sha256,
        "files": tree.files,
        "transformations": tree.transformations,
    }


async def resume_pending(
    state: SQLiteState,
    run_id: str,
    handler: Callable[[object], Awaitable[dict]],
    *,
    worker_count: int = 4,
) -> None:
    """Resume unfinished work, beginning a fresh attempt for each pending item.

    ``handler`` must install any filesystem artifact before returning its evidence.
    The evidence and completed transition are then committed as one SQLite unit.
    """
    state.initialize()
    state.create_run(run_id, worker_count)

    async def process(work: object) -> None:
        work_id = work["id"]
        attempt_id = f"{run_id}:{work_id}:{uuid.uuid4().hex}"
        state.begin_attempt(work_id, attempt_id)
        evidence = await handler(work)
        state.commit_stage(work_id, attempt_id, evidence)

    try:
        await BoundedWorkerPool(worker_count).run(state.pending_work(), process)
    except BaseException:
        state.complete_run(run_id, "INTERRUPTED")
        raise
    state.complete_run(run_id)


__all__ = ["ingest_task", "resume_pending"]
