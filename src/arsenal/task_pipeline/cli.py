from itertools import islice
from pathlib import Path
from typing import Annotated

import harbor
import typer

from arsenal.task_pipeline.domain import load_source_config
from arsenal.task_pipeline.source_ingestion.harbor_hub import HarborHubAdapter


app = typer.Typer(add_completion=False, invoke_without_command=True)


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            is_flag=True,
            help="Show the installed Harbor version.",
        ),
    ] = False,
) -> None:
    if version:
        typer.echo(harbor.__version__)
        raise typer.Exit


@app.command("sources")
def list_sources(
    config: Annotated[
        Path,
        typer.Option("--config", exists=True, dir_okay=False),
    ] = Path("config/sources.yaml"),
) -> None:
    """List candidates from the configured, pinned Harbor sources."""
    for candidate in HarborHubAdapter(load_source_config(config)).enumerate_candidates():
        typer.echo(
            f"{candidate.provider}/{candidate.dataset}@{candidate.revision}"
            f"\t{candidate.task_id}\t{candidate.use_policy.value}"
        )


@app.command("materialize")
def materialize(
    config: Annotated[
        Path,
        typer.Option("--config", exists=True, dir_okay=False),
    ] = Path("config/sources.yaml"),
    destination: Annotated[
        Path,
        typer.Option("--destination", file_okay=False),
    ] = Path("staged"),
    limit: Annotated[int, typer.Option("--limit", min=1)] = 1,
) -> None:
    """Materialize a bounded number of pinned Harbor tasks."""
    adapter = HarborHubAdapter(load_source_config(config))
    for candidate in islice(adapter.enumerate_candidates(), limit):
        typer.echo(adapter.materialize(candidate, destination))
