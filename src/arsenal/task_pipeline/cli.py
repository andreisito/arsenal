from itertools import islice
from pathlib import Path
from typing import Annotated
from uuid import uuid4

import harbor
import typer

from arsenal.task_pipeline.domain import load_source_config
from arsenal.task_pipeline.source_ingestion.harbor_hub import HarborHubAdapter
from arsenal.task_pipeline.state.sqlite import SQLiteState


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


@app.command("resume")
def resume(
    state: Annotated[Path, typer.Option("--state", exists=True, dir_okay=False)],
    workers: Annotated[int, typer.Option("--workers", min=1)] = 4,
    run_id: Annotated[str | None, typer.Option("--run-id")] = None,
) -> None:
    """Show pending durable work and record a bounded resume run.

    Stage-specific handlers are supplied by the ingestion application; this command
    provides the operator-facing state check without inventing work for an unknown stage.
    """
    database = SQLiteState(state)
    database.initialize()
    pending = database.pending_work()
    if run_id is not None:
        database.create_run(run_id, workers)
    typer.echo(f"pending={len(pending)} workers={workers} run={run_id or uuid4().hex}")
