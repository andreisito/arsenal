from pathlib import Path

from arsenal.task_pipeline.catalog import Catalog


def test_quarantine_and_reinstate_preserve_history(tmp_path: Path) -> None:
    catalog = Catalog(tmp_path / "catalog.sqlite")
    source = {"provider": "hub", "dataset": "set", "revision": "1.0.0", "task_id": "task", "use_policy": "evaluation"}
    digest = "a" * 64
    catalog.record_certified(source, digest, "s", "default", "1", [{"check_id": "hygiene", "status": "PASS"}], tmp_path, checks=["hygiene"])
    catalog.quarantine(digest, "alice", "bad output")
    assert catalog.select([digest]) == []
    catalog.reinstate(digest, "bob", "fixed")
    assert len(catalog.select([digest])) == 1
    assert [(row["action"], row["actor"]) for row in catalog.history(digest)] == [("QUARANTINE", "alice"), ("REINSTATE", "bob")]
