from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from harbor.models.trial.config import AgentConfig

from arsenal.task_pipeline.catalog import Catalog


class SelectionError(ValueError):
    pass


@dataclass(frozen=True)
class EvaluationSelection:
    generation: int
    tasks: tuple[dict[str, Any], ...]
    agents: tuple[dict[str, Any], ...]

    @property
    def hashes(self) -> tuple[str, ...]:
        return tuple(task["bundle_hash"] for task in self.tasks)


def resolve_selection(
    catalog: Catalog,
    bundle_hashes: Iterable[str],
    agents: Iterable[dict[str, Any] | AgentConfig],
    *,
    use: str = "evaluation",
) -> EvaluationSelection:
    requested = list(bundle_hashes)
    generation, entries = catalog.select_snapshot(requested, use)
    selected = {entry["bundle_hash"] for entry in entries}
    missing = [bundle_hash for bundle_hash in requested if bundle_hash not in selected]
    if missing:
        raise SelectionError(f"ineligible or unknown bundle hash: {', '.join(missing)}")
    if not requested:
        raise SelectionError("at least one bundle hash is required")
    normalized_agents = tuple(
        (agent if isinstance(agent, AgentConfig) else AgentConfig.model_validate(agent))
        .model_dump(mode="json", exclude_none=True)
        for agent in agents
    )
    if not normalized_agents:
        raise SelectionError("at least one agent is required")
    return EvaluationSelection(generation, tuple(entries), normalized_agents)


select_matrix = resolve_selection


__all__ = [
    "EvaluationSelection", "SelectionError", "resolve_selection", "select_matrix",
]
