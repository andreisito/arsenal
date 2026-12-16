import json
from pathlib import Path


def test_dashboard_is_provisioned_with_health_panels():
    dashboard = json.loads((Path(__file__).parents[1] / "observability/grafana/dashboards/pipeline.json").read_text())
    titles = {panel["title"] for panel in dashboard["panels"]}
    assert {"Stage throughput", "Stage latency", "Active workers", "Failures"} <= titles
