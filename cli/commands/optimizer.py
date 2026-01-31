"""
trad optimizer - Optimizer listing and detail commands.

Usage:
    trad optimizer list [--desc]
    trad optimizer <name> [--desc]
"""

from typing import Optional

import typer
from rich.console import Console

from cli.registry.optimizer_registry import get_optimizers, get_optimizer
from cli.formatters.tables import optimizer_list_table
from cli.formatters.panels import optimizer_detail_panel

app = typer.Typer(
    context_settings={"allow_interspersed_args": True},
)
console = Console()


@app.callback(invoke_without_command=True)
def main(
    name: Optional[str] = typer.Argument(None, help="ID del optimizador, o 'list' para listar todos."),
    desc: bool = typer.Option(False, "--desc", help="Incluir descripcion detallada."),
):
    """Optimizadores de estrategias. Usa 'list' para listar o un ID para ver detalles."""
    if name is None:
        console.print("Usa [cyan]trad optimizer list[/] o [cyan]trad optimizer <nombre>[/]")
        raise typer.Exit()

    if name == "list":
        optimizers = get_optimizers()
        console.print(optimizer_list_table(optimizers, show_desc=desc))
        return

    info = get_optimizer(name)
    if info is None:
        console.print(f"[red]Optimizador '{name}' no encontrado.[/]")
        optimizers = get_optimizers()
        console.print(f"Disponibles: {', '.join(optimizers.keys())}")
        raise typer.Exit(1)
    if desc:
        console.print(optimizer_detail_panel(name, info))
    else:
        console.print(f"[bold]{info['name']}[/] ({name})")
        console.print(f"  {info['description']}")
