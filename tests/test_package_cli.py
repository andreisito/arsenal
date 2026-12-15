from typer.testing import CliRunner

import harbor

from arsenal.task_pipeline.cli import app


runner = CliRunner()


def test_cli_help_and_harbor_version() -> None:
    help_result = runner.invoke(app, ["--help"])
    version_result = runner.invoke(app, ["--version"])

    assert help_result.exit_code == 0
    assert "--version" in help_result.stdout
    assert version_result.exit_code == 0
    assert version_result.stdout.strip() == harbor.__version__
