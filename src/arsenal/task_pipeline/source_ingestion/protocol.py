from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

from arsenal.task_pipeline.domain import SourceRef


class SourceAdapter(Protocol):
    def enumerate_candidates(self) -> Iterable[SourceRef]:
        """Return candidates with their complete source identity and use policy."""

    def materialize(self, candidate: SourceRef, destination: Path) -> Path:
        """Materialize one candidate into the destination directory."""


__all__ = ["SourceAdapter"]
