"""Rich panel formatters for detailed CLI output."""

from typing import Dict, Any

from rich.console import Group
from rich.panel import Panel
from rich.text import Text

from cli.formatters.tables import parameter_table


def strategy_detail_panel(strategy_id: str, info: Dict[str, Any]) -> Panel:
    desc = Text(info["description"], style="italic")
    params = parameter_table(info["parameters"])
    content = Group(desc, Text(""), params)
    return Panel(
        content,
        title=f"[bold cyan]{info['name']}[/] [dim]({strategy_id})[/]",
        border_style="cyan",
        padding=(1, 2),
    )


def optimizer_detail_panel(optimizer_id: str, info: Dict[str, Any]) -> Panel:
    lines = []
    lines.append(Text(info["description"], style="italic"))
    lines.append(Text(""))
    lines.append(Text.assemble(("Complejidad: ", "bold"), (info.get("complexity", "N/A"), "yellow")))
    lines.append(Text.assemble(
        ("Paralelo: ", "bold"),
        ("Si" if info.get("parallel") else "No", "green" if info.get("parallel") else "red"),
    ))
    lines.append(Text(""))
    lines.append(parameter_table(info["parameters"]))
    content = Group(*lines)
    return Panel(
        content,
        title=f"[bold cyan]{info['name']}[/] [dim]({optimizer_id})[/]",
        border_style="cyan",
        padding=(1, 2),
    )
