import hashlib
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from arsenal.task_pipeline.normalization.tree_manifest import tree_sha256


@dataclass(frozen=True)
class Transformation:
    rule: str
    version: str
    path: str
    before_sha256: str
    after_sha256: str

    def as_dict(self) -> dict[str, str]:
        return {
            "rule": self.rule,
            "version": self.version,
            "path": self.path,
            "before_sha256": self.before_sha256,
            "after_sha256": self.after_sha256,
        }


@dataclass(frozen=True)
class NormalizedTree:
    path: Path
    source_sha256: str
    tree_sha256: str
    files: list[dict]
    transformations: list[dict[str, str]]


Transform = Callable[[Path], None]


def normalize_tree(
    source: Path,
    staged: Path,
    transforms: Iterable[tuple[str, str, str, Transform]] = (),
) -> NormalizedTree:
    """Copy a source snapshot, then apply only explicitly supplied transforms."""
    source_digest = tree_sha256(source)
    shutil.copytree(source, staged, symlinks=True)
    records: list[dict[str, str]] = []
    for rule, version, relative, transform in transforms:
        target = staged / relative
        before = _file_digest(target)
        transform(target)
        after = _file_digest(target)
        records.append(
            Transformation(rule, version, relative, before, after).as_dict()
        )

    files = _manifest_files(staged)
    return NormalizedTree(
        staged,
        source_digest,
        tree_sha256(staged),
        files,
        records,
    )


def _manifest_files(root: Path) -> list[dict]:
    files = []
    for path in sorted(path for path in root.rglob("*") if path.is_file()):
        relative = path.relative_to(root).as_posix()
        mode = path.stat().st_mode & 0o777
        data = path.read_bytes()
        files.append(
            {
                "path": relative,
                "size": len(data),
                "mode": f"{mode:04o}",
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )
    return files


def _file_digest(path: Path) -> str:
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    return tree_sha256(path)


__all__ = ["NormalizedTree", "Transformation", "normalize_tree"]
