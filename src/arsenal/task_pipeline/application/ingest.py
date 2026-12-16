import json
import tempfile
from pathlib import Path

from arsenal.task_pipeline.normalization.hygiene import validate_task
from arsenal.task_pipeline.normalization.normalization import NormalizedTree, normalize_tree
from arsenal.task_pipeline.storage.content_store import ContentStore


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


__all__ = ["ingest_task"]
