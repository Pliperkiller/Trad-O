"""
trad info - Framework information.
"""

from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.table import Table
from rich.console import Group

from cli import __version__

console = Console()


def run():
    """Muestra informacion general del framework Trad-O."""
    modules_table = Table(show_header=True, header_style="bold")
    modules_table.add_column("Modulo", style="cyan")
    modules_table.add_column("Descripcion")
    modules_table.add_column("Estado", justify="center")

    modules = [
        ("StrategyTrader", "Motor de estrategias, backtesting, optimizacion", "strategytrader.strategy"),
        ("DataExtractor", "Extraccion de datos de mercado", "dataextractor"),
        ("Optimus", "Framework de optimizacion avanzada", "optimus"),
        ("MinMaxer", "Deteccion ML de minimos/maximos", "minmaxer"),
        ("fyGraphr", "Frontend de visualizacion (React)", None),
    ]

    for name, desc, import_path in modules:
        if import_path is None:
            status = "[dim]N/A[/]"
        else:
            try:
                __import__(import_path)
                status = "[green]OK[/]"
            except ImportError:
                status = "[red]No disponible[/]"
        modules_table.add_row(name, desc, status)

    strategies_count = 0
    try:
        from cli.registry.strategy_registry import get_strategies
        strategies_count = len(get_strategies())
    except Exception:
        pass

    optimizers_count = 0
    try:
        from cli.registry.optimizer_registry import get_optimizers
        optimizers_count = len(get_optimizers())
    except Exception:
        pass

    summary = Text.assemble(
        ("Version: ", "bold"), (f"v{__version__}", "green"), "\n",
        ("Estrategias: ", "bold"), (str(strategies_count), "cyan"), "\n",
        ("Optimizadores: ", "bold"), (str(optimizers_count), "cyan"), "\n\n",
    )

    content = Group(summary, modules_table)
    panel = Panel(
        content,
        title="[bold]Trad-O Framework[/]",
        border_style="blue",
        padding=(1, 2),
    )
    console.print(panel)
