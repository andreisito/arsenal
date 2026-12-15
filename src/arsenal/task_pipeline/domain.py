from enum import StrEnum
from pathlib import Path
from typing import Annotated

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator


class UsePolicy(StrEnum):
    EVALUATION = "evaluation"
    INGESTION_SCALE = "ingestion-scale"


def _pinned_revision(value: str) -> str:
    value = value.strip()
    if not value or value.lower() in {"latest", "main", "master", "head"}:
        raise ValueError("revision must be an immutable version or commit")
    if any(token in value for token in ("*", "^", "~", ">", "<", " ")):
        raise ValueError("revision must be an immutable version or commit")
    return value


class SourceRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str = Field(min_length=1)
    dataset: str = Field(min_length=1)
    revision: Annotated[str, Field(min_length=1)]
    task_id: str = Field(min_length=1)
    use_policy: UsePolicy

    _validate_revision = field_validator("revision")(_pinned_revision)


CandidateRef = SourceRef


class SourceDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str = Field(min_length=1)
    dataset: str = Field(min_length=1)
    revision: Annotated[str, Field(min_length=1)]
    use_policy: UsePolicy

    _validate_revision = field_validator("revision")(_pinned_revision)


class SourceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sources: list[SourceDefinition]
    leak_patterns: dict[str, str] = Field(default_factory=dict)


def load_source_config(path: Path) -> SourceConfig:
    with path.open() as source_file:
        document = yaml.safe_load(source_file)
    return SourceConfig.model_validate(document)


__all__ = [
    "SourceConfig",
    "SourceDefinition",
    "SourceRef",
    "CandidateRef",
    "UsePolicy",
    "ValidationError",
    "load_source_config",
]
