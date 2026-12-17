from pathlib import Path
import re

import pytest
from pydantic import ValidationError

from arsenal.task_pipeline.domain import SourceRef, UsePolicy, load_source_config


def test_config_contains_pinned_evaluation_sources_and_scale_fixture() -> None:
    config = load_source_config(Path("config/sources.yaml"))

    assert [(source.dataset, source.use_policy) for source in config.sources] == [
        ("terminal-bench/terminal-bench-2-1", UsePolicy.EVALUATION),
        ("terminal-bench-science/terminal-bench-science", UsePolicy.EVALUATION),
        ("openthoughts/tasktrove-exp-rpt-stack-bash-v3", UsePolicy.INGESTION_SCALE),
    ]
    assert all(source.provider == "harbor" for source in config.sources)
    assert all(re.fullmatch(r"sha256:[0-9a-f]{64}", source.revision) for source in config.sources)


def test_source_ref_preserves_identity_and_policy() -> None:
    source = SourceRef(
        provider="harbor",
        dataset="terminal-bench",
        revision="2.1.0",
        task_id="hello-world",
        use_policy="evaluation",
    )

    assert source.model_dump() == {
        "provider": "harbor",
        "dataset": "terminal-bench",
        "revision": "2.1.0",
        "task_id": "hello-world",
        "use_policy": UsePolicy.EVALUATION,
    }


@pytest.mark.parametrize("revision", ["latest", "main", "v3~1", "2.*"])
def test_source_refs_reject_floating_revisions(revision: str) -> None:
    with pytest.raises(ValidationError, match="immutable"):
        SourceRef(
            provider="harbor",
            dataset="tasktrove/stack-bash",
            revision=revision,
            task_id="task-1",
            use_policy=UsePolicy.INGESTION_SCALE,
        )
