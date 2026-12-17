import json
from itertools import islice
from pathlib import Path
from typing import Annotated
from uuid import uuid4

import harbor
import typer

from arsenal.task_pipeline.domain import load_source_config
from arsenal.task_pipeline.certification import RuntimeRunner, certify
from arsenal.task_pipeline.execution import execute
from arsenal.task_pipeline.harbor.runtime import HarborRuntime
from arsenal.task_pipeline.profiles import load_profiles, select_profile
from arsenal.task_pipeline.source_ingestion.harbor_hub import HarborHubAdapter
from arsenal.task_pipeline.state.sqlite import EvidenceDatabase
from arsenal.task_pipeline.state.sqlite import SQLiteState
from arsenal.task_pipeline.catalog import Catalog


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


@app.command("certify")
def certify_command(
    task: Annotated[Path, typer.Option("--task", exists=True, file_okay=False)],
    digest: Annotated[str, typer.Option("--digest")],
    family: Annotated[str, typer.Option("--family")] = "harbor",
    profile_version: Annotated[str | None, typer.Option("--profile-version")] = None,
    profiles: Annotated[Path, typer.Option("--profiles", exists=True, dir_okay=False)] = Path("config/profiles.yaml"),
    state: Annotated[Path, typer.Option("--state", dir_okay=False)] = Path("state/evidence.sqlite"),
) -> None:
    profile = select_profile(load_profiles(profiles), family, profile_version)
    with EvidenceDatabase(state) as database:
        runtime = HarborRuntime(trials_dir=state.parent / "certification-trials")
        result = certify(task, digest, profile, database, RuntimeRunner(runtime))
    typer.echo(result.status)
    for item in result.evidence:
        typer.echo(f"{item['check_id']}\t{item['status']}")


@app.command("quarantine")
def quarantine(
    bundle_hash: Annotated[str, typer.Argument()],
    database: Annotated[Path, typer.Option("--database")],
    actor: Annotated[str, typer.Option("--actor")],
    reason: Annotated[str, typer.Option("--reason")],
) -> None:
    """Withdraw one published bundle hash from future selections."""
    Catalog(database).quarantine(bundle_hash, actor, reason)


@app.command("reinstate")
def reinstate(
    bundle_hash: Annotated[str, typer.Argument()],
    database: Annotated[Path, typer.Option("--database")],
    actor: Annotated[str, typer.Option("--actor")],
    reason: Annotated[str, typer.Option("--reason")],
) -> None:
    """Restore one quarantined bundle hash to future selections."""
    Catalog(database).reinstate(bundle_hash, actor, reason)


@app.command("run")
def run_command(
    database: Annotated[Path, typer.Option("--database", exists=True, dir_okay=False)],
    bundle_hash: Annotated[str, typer.Option("--bundle-hash")],
    task: Annotated[str, typer.Option("--task", help="The catalog source task ID.")],
    run_id: Annotated[str, typer.Option("--run-id", help="Reuse this ID to read its recorded result.")],
) -> None:
    """Run one published task with Harbor's oracle and print the recorded result."""
    try:
        record = execute(Catalog(database), bundle_hash, task, run_id, HarborRuntime())
    except ValueError as error:
        raise typer.BadParameter(str(error)) from error
    typer.echo(json.dumps(record, sort_keys=True))
    if record["status"] != "PASS":
        raise typer.Exit(1)
