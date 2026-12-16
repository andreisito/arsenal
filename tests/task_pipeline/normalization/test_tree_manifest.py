import os
from pathlib import Path

from arsenal.task_pipeline.normalization.tree_manifest import tree_sha256


def test_tree_sha256_uses_sorted_posix_relative_paths(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    for root, files in ((first, ("z.txt", "nested/a.txt")), (second, ("nested/a.txt", "z.txt"))):
        for name in files:
            file_path = root / name
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_bytes(name.encode())

    assert tree_sha256(first) == tree_sha256(second)


def test_tree_sha256_includes_executable_mode_changes(tmp_path: Path) -> None:
    file_path = tmp_path / "script"
    file_path.write_bytes(b"#!/bin/sh\n")

    os.chmod(file_path, 0o644)
    non_executable = tree_sha256(tmp_path)
    os.chmod(file_path, 0o755)
    executable = tree_sha256(tmp_path)
    os.chmod(file_path, 0o744)

    assert executable != non_executable
    assert tree_sha256(tmp_path) != executable


def test_tree_sha256_uses_file_bytes_and_does_not_modify_them(tmp_path: Path) -> None:
    file_path = tmp_path / "data.bin"
    source_bytes = b"\x00source\xff"
    file_path.write_bytes(source_bytes)

    digest = tree_sha256(tmp_path)

    file_path.write_bytes(b"changed")
    assert tree_sha256(tmp_path) != digest
    file_path.write_bytes(source_bytes)
    assert file_path.read_bytes() == source_bytes


def test_tree_sha256_ignores_file_timestamps(tmp_path: Path) -> None:
    file_path = tmp_path / "data.txt"
    file_path.write_bytes(b"same bytes")
    first = tree_sha256(tmp_path)
    os.utime(file_path, (1, 2))

    assert tree_sha256(tmp_path) == first
