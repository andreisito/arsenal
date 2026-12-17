from __future__ import annotations

from collections.abc import Iterable, Mapping

from arsenal.task_pipeline.domain import UsePolicy


def allows(policy: UsePolicy | str, use: str) -> bool:
    """Return whether a source policy permits the requested catalog use."""
    policy = UsePolicy(policy)
    if use == UsePolicy.EVALUATION.value:
        return True
    return use in {"training", UsePolicy.INGESTION_SCALE.value} and policy == UsePolicy.INGESTION_SCALE


def certification_complete(certification: Mapping[str, object], checks: Iterable[object] = ()) -> bool:
    """Require a successful certification and complete, passing evidence."""
    if certification.get("status") != "CERTIFIED":
        return False
    evidence = certification.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        return False
    expected = {getattr(check, "value", check) for check in checks}
    actual = {item.get("check_id") for item in evidence if isinstance(item, Mapping)}
    return all(
        isinstance(item, Mapping) and item.get("status") == "PASS" for item in evidence
    ) and (not expected or expected == actual)


__all__ = ["allows", "certification_complete"]
