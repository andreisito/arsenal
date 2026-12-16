import json
import tempfile
import uuid
from collections.abc import Awaitable, Callable
import time
from pathlib import Path

from arsenal.task_pipeline.normalization.hygiene import validate_task
from arsenal.task_pipeline.normalization.normalization import NormalizedTree, normalize_tree
from arsenal.task_pipeline.storage.content_store import ContentStore
from arsenal.task_pipeline.state.sqlite import SQLiteState
from arsenal.task_pipeline.workers import BoundedWorkerPool
from arsenal.task_pipeline.state.sqlite import EvidenceDatabase
from arsenal.task_pipeline.normalization.tree_manifest import tree_sha256


def ingest_task(
    source: Path,
    store_root: Path,
    task_id: str,
    leak_patterns: dict[str, str] | None = None,
    transforms=(),
    evidence_path: Path | None = None,
    lint_runner=None,
) -> Path:
    """Validate, normalize, manifest, verify, and publish one task tree."""
    source_digest = tree_sha256(source)
    database = EvidenceDatabase(evidence_path) if evidence_path else None
    started = time.monotonic()
    try:
        validate_task(source, task_id, leak_patterns or {})
    except Exception as error:
        if database:
            database.record(_static_record(source_digest, "hygiene", "FAIL", str(error), started))
            database.close()
        raise
    if database:
        database.record(_static_record(source_digest, "hygiene", "PASS", None, started))
        if lint_runner:
            database.record(_static_record(source_digest, "lint", "PASS", lint_runner(source), started))
        database.close()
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



def _static_record(digest: str, check: str, status: str, result, started: float) -> dict:
    return {
        "task_digest": f"source:{digest}", "check_id": check,
        "profile_family": "static", "profile_version": "1", "harbor_version": "unknown",
        "attempt": 1, "status": status, "result": {"error": result} if result else {},
        "command": {}, "artifact": None,
        "duration_ms": round((time.monotonic() - started) * 1000, 3),
    }


__all__ = ["ingest_task", "resume_pending"]
