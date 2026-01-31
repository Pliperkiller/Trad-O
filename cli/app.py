"""
Trad-O CLI main application.

Entry point: `trad` command via pyproject.toml console_scripts.
"""

import typer

from cli import __version__
from cli.commands import strategy, optimizer, download, backtest, cache, info

app = typer.Typer(
    name="trad",
    help="Trad-O: Framework de trading algoritmico.",
    no_args_is_help=True,
    rich_markup_mode="rich",
)

app.add_typer(strategy.app, name="strategy", help="Estrategias de trading.")
app.add_typer(optimizer.app, name="optimizer", help="Optimizadores de estrategias.")
app.add_typer(download.app, name="download", help="Descarga de datos OHLCV.")
app.add_typer(backtest.app, name="backtest", help="Backtesting de estrategias.")
app.add_typer(cache.app, name="cache", help="Cache de datos OHLCV.")


@app.command("info")
def info_cmd():
    """Muestra informacion general del framework Trad-O."""
    info.run()


def version_callback(value: bool):
    if value:
        typer.echo(f"trad v{__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False, "--version", "-v",
        callback=version_callback,
        is_eager=True,
        help="Mostrar version del CLI.",
    ),
):
    """Trad-O: Framework de trading algoritmico."""
