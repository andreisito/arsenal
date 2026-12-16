from pathlib import Path

import pytest

from arsenal.task_pipeline.catalog import Catalog
from arsenal.task_pipeline.job_config import SelectionError, resolve_selection


def _catalog(tmp_path: Path) -> tuple[Catalog, str]:
    catalog = Catalog(tmp_path / "catalog.sqlite")
    digest = "a" * 64
    catalog.record(
        {"provider": "hub", "dataset": "set", "revision": "1.0.0", "task_id": "task", "use_policy": "evaluation"},
        digest, "source", "default", "1", [{"check_id": "hygiene", "status": "PASS"}], tmp_path,
    )
    return catalog, digest


def test_selection_reads_one_generation_and_preserves_agent_matrix(tmp_path: Path) -> None:
    catalog, digest = _catalog(tmp_path)
    agents = [{"name": "opencode", "model_name": "model-a"}, {"name": "mini-swe-agent", "model_name": "model-b"}]

    selection = resolve_selection(catalog, [digest], agents)

    assert selection.generation == 1
    assert [agent["name"] for agent in selection.agents] == ["opencode", "mini-swe-agent"]


def test_selection_rejects_unknown_hash(tmp_path: Path) -> None:
    catalog, _ = _catalog(tmp_path)
    with pytest.raises(SelectionError, match="ineligible or unknown"):
        resolve_selection(catalog, ["b" * 64], [{"name": "opencode"}])


def test_snapshot_tracks_quarantine_and_reinstatement(tmp_path: Path) -> None:
    catalog, digest = _catalog(tmp_path)
    catalog.quarantine(digest, "operator", "review")
    assert catalog.select_snapshot([digest]) == (2, [])
    catalog.reinstate(digest, "operator", "resolved")
    assert resolve_selection(catalog, [digest], [{"name": "nop"}]).generation == 3
