import json
import shutil
import tempfile
from pathlib import Path

from arsenal.task_pipeline.normalization.tree_manifest import tree_sha256


class ContentStore:
    """Publish complete normalized trees under their content digest."""

    def __init__(self, root: Path):
        self.root = root

    def put_tree(self, tree: Path, manifest: dict) -> Path:
        digest = tree_sha256(tree)
        if digest != manifest["tree_sha256"]:
            raise ValueError("tree manifest digest does not match tree")

        object_path = self.root / "objects" / "sha256" / digest[:2] / digest
        if object_path.exists():
            return object_path

        object_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=object_path.parent) as temporary:
            pending = Path(temporary) / digest
            pending.mkdir()
            shutil.copytree(tree, pending / "tree")
            if tree_sha256(pending / "tree") != digest:
                raise ValueError("published tree failed verification")
            (pending / "manifest.json").write_text(
                json.dumps(manifest, indent=2, sort_keys=True) + "\n"
            )
            pending.rename(object_path)
        return object_path


__all__ = ["ContentStore"]
