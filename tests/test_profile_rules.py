from pathlib import Path

import pytest
from pydantic import ValidationError

from arsenal.task_pipeline.profiles import CheckId, load_profiles, select_profile


def test_profile_selection_and_unknown_check_rejection(tmp_path: Path):
    path = tmp_path / "profiles.yaml"
    path.write_text("profiles:\n  - family: demo\n    version: '1'\n    checks: [nop, oracle]\n")
    profile = select_profile(load_profiles(path), "demo")
    assert profile.checks == [CheckId.NOP, CheckId.ORACLE]
    with pytest.raises(ValidationError):
        path.write_text("profiles:\n  - family: demo\n    version: '1'\n    checks: [bogus]\n")
        load_profiles(path)
