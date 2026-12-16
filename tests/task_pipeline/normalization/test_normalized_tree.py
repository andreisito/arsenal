import hashlib
import json
from pathlib import Path

from arsenal.task_pipeline.application.ingest import ingest_task


def test_ingest_preserves_source_and_publishes_complete_normalized_tree(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    original = b"#!/bin/sh\necho hi\n"
    (source / "run.sh").write_bytes(original)
    (source / "README").write_text("hello")
    before = {path.relative_to(source): path.read_bytes() for path in source.rglob("*") if path.is_file()}

    first = ingest_task(source, tmp_path / "data", "task")
    second = ingest_task(source, tmp_path / "data", "task")

    assert first == second
    assert (first / "tree" / "run.sh").read_bytes() == original
    assert {path.relative_to(source): path.read_bytes() for path in source.rglob("*") if path.is_file()} == before

    manifest = json.loads((first / "manifest.json").read_text())
    assert manifest["source_sha256"] != ""
    assert manifest["tree_sha256"] == first.name
    assert manifest["transformations"] == []
    assert {entry["path"] for entry in manifest["files"]} == {"README", "run.sh"}
    assert all(set(entry) == {"path", "size", "mode", "sha256"} for entry in manifest["files"])


def test_ingest_records_an_allowlisted_transformation(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "instruction.md").write_text("hello\r\n")

    def normalize_newlines(path: Path) -> None:
        path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))

    result = ingest_task(
        source,
        tmp_path / "data",
        "task",
        transforms=(("newline", "1", "instruction.md", normalize_newlines),),
    )

    manifest = json.loads((result / "manifest.json").read_text())
    assert (result / "tree" / "instruction.md").read_bytes() == b"hello\n"
    transformation = manifest["transformations"]
    assert transformation[0]["rule"] == "newline"
    assert transformation[0]["version"] == "1"
    assert transformation[0]["path"] == "instruction.md"
    assert transformation[0]["before_sha256"] == hashlib.sha256(b"hello\r\n").hexdigest()
    assert transformation[0]["after_sha256"] == hashlib.sha256(b"hello\n").hexdigest()
