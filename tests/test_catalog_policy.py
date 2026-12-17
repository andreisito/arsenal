from pathlib import Path

import pytest

from arsenal.task_pipeline.catalog import Catalog
from arsenal.task_pipeline.domain import SourceRef


def source(policy: str) -> SourceRef:
    return SourceRef(provider="hub", dataset="set", revision="1.0.0", task_id="task", use_policy=policy)


def test_catalog_requires_complete_certification_and_applies_source_policy(tmp_path: Path) -> None:
    catalog = Catalog(tmp_path / "catalog.sqlite")
    with pytest.raises(ValueError, match="CERTIFIED"):
        catalog.record_certified(source("evaluation"), "a" * 64, "s", "default", "1", [], tmp_path)

    catalog.record_certified(
        source("evaluation"), "a" * 64, "s", "default", "1", [{"check_id": "hygiene", "status": "PASS"}], tmp_path,
        allowed_uses=["evaluation"], checks=["hygiene"],
    )
    catalog.record_certified(
        source("ingestion-scale").model_copy(update={"task_id": "other"}), "a" * 64, "s", "default", "1",
        [{"check_id": "hygiene", "status": "PASS"}], tmp_path, allowed_uses=["training"], checks=["hygiene"],
    )
    assert catalog.select(["a" * 64], "training")[0]["task_id"] == "other"
