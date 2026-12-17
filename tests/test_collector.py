from pathlib import Path


ROOT = Path(__file__).parents[1]


def test_observability_profile_is_optional():
    compose = (ROOT / "compose.yaml").read_text()
    assert "profiles: [observability]" in compose
    assert "otel-collector" in compose and "prometheus" in compose and "tempo" in compose
