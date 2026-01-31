"""
trad strategy - Strategy listing and detail commands.

Usage:
    trad strategy list [--desc]
    trad strategy <name> [--desc]
"""

from typing import Optional

import typer
from rich.console import Console

from cli.registry.strategy_registry import get_strategies, get_strategy
from cli.formatters.tables import strategy_list_table
from cli.formatters.panels import strategy_detail_panel

app = typer.Typer(
    context_settings={"allow_interspersed_args": True},
)
console = Console()


@app.callback(invoke_without_command=True)
def main(
    name: Optional[str] = typer.Argument(None, help="ID de la estrategia, o 'list' para listar todas."),
    desc: bool = typer.Option(False, "--desc", help="Incluir descripcion detallada."),
):
    """Estrategias de trading. Usa 'list' para listar o un ID para ver detalles."""
    if name is None:
        console.print("Usa [cyan]trad strategy list[/] o [cyan]trad strategy <nombre>[/]")
        raise typer.Exit()

    if name == "list":
        strategies = get_strategies()
        if not strategies:
            console.print("[yellow]No se encontraron estrategias registradas.[/]")
            raise typer.Exit(1)
        console.print(strategy_list_table(strategies, show_desc=desc))
        return

    info = get_strategy(name)
    if info is None:
        console.print(f"[red]Estrategia '{name}' no encontrada.[/]")
        strategies = get_strategies()
        console.print(f"Disponibles: {', '.join(strategies.keys())}")
        raise typer.Exit(1)
    if desc:
        console.print(strategy_detail_panel(name, info))
    else:
        console.print(f"[bold]{info['name']}[/] ({name})")
        console.print(f"  {info['description']}")
