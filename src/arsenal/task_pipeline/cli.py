from typing import Annotated

import harbor
import typer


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
