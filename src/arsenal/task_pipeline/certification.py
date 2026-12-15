from __future__ import annotations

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


def certify(task: Path, digest: str, profile: Profile, database: EvidenceDatabase,
            runner: CheckRunner, artifact: str | None = None) -> Certification:
    evidence = []
    for check in profile.checks:
        cached = database.matching(digest, check.value, profile.family, profile.version, harbor.__version__)
        if cached is not None:
            evidence.append(cached)
            continue
        started = time.monotonic()
        try:
            result = runner.run(check, task)
            status = result.pop("status", "PASS")
        except Exception as error:  # runtime errors are evidence, not cache hits
            result, status = {"error": str(error)}, "FAIL"
        record = {
            "task_digest": digest, "check_id": check.value,
            "profile_family": profile.family, "profile_version": profile.version,
            "harbor_version": harbor.__version__, "attempt": 1,
            "status": status, "result": result, "command": result.get("command", {}),
            "artifact": artifact, "duration_ms": round((time.monotonic() - started) * 1000, 3),
        }
        previous = database.matching(digest, check.value, profile.family, profile.version, harbor.__version__)
        record["attempt"] = (previous or {}).get("attempt", 0) + 1
        database.record(record)
        evidence.append(record)
    return Certification(
        "CERTIFIED" if all(item["status"] == "PASS" for item in evidence) else "FAILED",
        evidence,
    )


class RuntimeRunner:
    def __init__(self, runtime: Any):
        self.runtime = runtime

    def run(self, check: CheckId, task: Path) -> dict[str, Any]:
        if check in (CheckId.HYGIENE, CheckId.LINT, CheckId.NOP, CheckId.ORACLE):
            return getattr(self.runtime, f"run_{check.value}")(task)
        return {"status": "NOT_APPLICABLE"}


__all__ = ["Certification", "CheckRunner", "RuntimeRunner", "certify"]
