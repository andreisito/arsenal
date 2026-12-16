from enum import StrEnum
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator


class CheckId(StrEnum):
    HYGIENE = "hygiene"
    LINT = "lint"
    NOP = "nop"
    ORACLE = "oracle"


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    family: str = Field(min_length=1)
    version: str = Field(min_length=1)
    checks: list[CheckId] = Field(min_length=1)
    binary_reward: bool = False

    @field_validator("checks")
    @classmethod
    def unique_checks(cls, value: list[CheckId]) -> list[CheckId]:
        if len(value) != len(set(value)):
            raise ValueError("profile checks must be unique")
        return value


class ProfileConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profiles: list[Profile] = Field(min_length=1)

    @field_validator("profiles")
    @classmethod
    def unique_profiles(cls, value: list[Profile]) -> list[Profile]:
        keys = [(profile.family, profile.version) for profile in value]
        if len(keys) != len(set(keys)):
            raise ValueError("profile family/version must be unique")
        return value


def load_profiles(path: Path) -> ProfileConfig:
    with path.open() as source_file:
        return ProfileConfig.model_validate(yaml.safe_load(source_file))


def select_profile(config: ProfileConfig, family: str, version: str | None = None) -> Profile:
    matches = [profile for profile in config.profiles if profile.family == family]
    if version is not None:
        matches = [profile for profile in matches if profile.version == version]
    if len(matches) != 1:
        raise ValueError(f"expected one profile for {family!r}, got {len(matches)}")
    return matches[0]


__all__ = ["CheckId", "Profile", "ProfileConfig", "load_profiles", "select_profile"]
