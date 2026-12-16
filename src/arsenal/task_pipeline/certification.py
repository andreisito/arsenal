from __future__ import annotations

import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import harbor

from arsenal.task_pipeline.profiles import CheckId, Profile
from arsenal.task_pipeline.state.sqlite import EvidenceDatabase


class CheckRunner(Protocol):
    def run(self, check: CheckId, task: Path) -> dict[str, Any]: ...


@dataclass(frozen=True)
class Certification:
    status: str
    evidence: list[dict[str, Any]]


_EXPECTED_REWARD = {CheckId.NOP: 0, CheckId.ORACLE: 1}


def certify(task: Path, digest: str, profile: Profile, database: EvidenceDatabase,
            runner: CheckRunner, artifact: str | None = None) -> Certification:
    evidence = []
    evidence_version = getattr(runner, "evidence_version", None)
    for check in profile.checks:
        cached = database.matching(digest, check.value, profile.family, profile.version, harbor.__version__)
        if (
            cached is not None
            and cached["status"] != "ERROR"
            and cached["result"].get("evidence_version") == evidence_version
            and cached["result"].get("binary_reward", False) == profile.binary_reward
        ):
            evidence.append(cached)
            continue
        started = time.monotonic()
        try:
            result = dict(runner.run(check, task))
            status = result.pop("status", "PASS")
        except Exception as error:
            result, status = {"error": type(error).__name__}, "ERROR"
        if profile.binary_reward and check in _EXPECTED_REWARD and status == "PASS":
            reward = result.get("reward")
            expected = _EXPECTED_REWARD[check]
            result["expected_reward"] = expected
            if type(reward) not in (int, float) or not math.isfinite(reward):
                result["error"] = "Missing or invalid binary reward"
                status = "ERROR"
            elif reward != expected:
                status = "FAIL"
        result["evidence_version"] = evidence_version
        result["binary_reward"] = profile.binary_reward
        record = {
            "task_digest": digest, "check_id": check.value,
            "profile_family": profile.family, "profile_version": profile.version,
            "harbor_version": harbor.__version__, "attempt": (cached or {}).get("attempt", 0) + 1,
            "status": status, "result": result, "command": result.get("command", {}),
            "artifact": result.get("artifact", artifact),
            "duration_ms": round((time.monotonic() - started) * 1000, 3),
        }
        database.record(record)
        evidence.append(record)
    return Certification(
        "CERTIFIED" if all(item["status"] == "PASS" for item in evidence) else "FAILED",
        evidence,
    )


class RuntimeRunner:
    evidence_version = "harbor-native-1"

    def __init__(self, runtime: Any):
        self.runtime = runtime

    def run(self, check: CheckId, task: Path) -> dict[str, Any]:
        if check in (CheckId.HYGIENE, CheckId.LINT, CheckId.NOP, CheckId.ORACLE):
            return getattr(self.runtime, f"run_{check.value}")(task)
        return {"status": "NOT_APPLICABLE"}


__all__ = ["Certification", "CheckRunner", "RuntimeRunner", "certify"]
