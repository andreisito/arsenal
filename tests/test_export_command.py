import json
from pathlib import Path

from typer.testing import CliRunner

from arsenal.task_pipeline.catalog import Catalog
from arsenal.task_pipeline.cli import app


def test_export_writes_deterministic_config_and_provenance(tmp_path: Path) -> None:
    catalog_path = tmp_path / "catalog.sqlite"
    digest = "a" * 64
    catalog = Catalog(catalog_path)
    catalog.record(
        {"provider": "hub", "dataset": "set", "revision": "1.0.0", "task_id": "task", "use_policy": "evaluation"},
        digest, "source", "default", "1", [{"check_id": "hygiene", "status": "PASS"}], tmp_path,
    )
    agents = tmp_path / "agents.json"
    agents.write_text(json.dumps([{"name": "opencode"}]))
    runner = CliRunner()

    arguments = ["export", "--catalog", str(catalog_path), "--hash", digest, "--agents", str(agents), "--destination", str(tmp_path / "exports")]
    result = runner.invoke(app, arguments)
    assert result.exit_code == 0, result.stdout
    export_dir = Path(result.stdout.strip())
    assert json.loads((export_dir / "config.json").read_text())["n_concurrent_trials"] == 1
    sidecar = json.loads((export_dir / "provenance.json").read_text())
    assert sidecar["published_hashes"] == [digest]
    repeated = runner.invoke(app, arguments)
    assert repeated.exit_code == 0, repeated.output
    assert repeated.stdout.strip() == str(export_dir)
