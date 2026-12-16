from pathlib import Path

from arsenal.task_pipeline.catalog import Catalog
from arsenal.task_pipeline.domain import SourceRef
from arsenal.task_pipeline.normalization.tree_manifest import tree_sha256
from arsenal.task_pipeline.publication import Publisher
from arsenal.task_pipeline.storage.content_store import ContentStore


def test_publication_is_complete_and_retry_is_idempotent(tmp_path: Path) -> None:
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / "task.txt").write_text("hello")
    digest = tree_sha256(tree)
    source = SourceRef(provider="hub", dataset="set", revision="1.0.0", task_id="task", use_policy="evaluation")
    manifest = {"source_sha256": "s", "tree_sha256": digest, "files": [], "transformations": []}
    publisher = Publisher(Catalog(tmp_path / "catalog.sqlite"), ContentStore(tmp_path / "store"), tmp_path / "catalog.json")
    publisher.publish(source, tree, manifest, profile_family="default", profile_version="1", evidence=[{"check_id": "hygiene", "status": "PASS"}])
    publisher.publish(source, tree, manifest, profile_family="default", profile_version="1", evidence=[{"check_id": "hygiene", "status": "PASS"}])
    assert len(publisher.catalog.entries()) == 1
    assert publisher.catalog.generation() == 1
    assert publisher.catalog.entries()[0]["bundle_path"] == str(tmp_path / "store" / "objects" / "sha256" / digest[:2] / digest)
