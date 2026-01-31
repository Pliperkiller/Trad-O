"""Rich table formatters for CLI output."""

from typing import Dict, Any, List

from rich.table import Table


def strategy_list_table(
    strategies: Dict[str, Dict[str, Any]],
    show_desc: bool = False,
) -> Table:
    table = Table(title="Estrategias Disponibles", show_lines=True)
    table.add_column("#", style="dim", width=4)
    table.add_column("ID", style="cyan")
    table.add_column("Nombre", style="bold")
    if show_desc:
        table.add_column("Descripcion", style="italic", max_width=60)

    for idx, (sid, info) in enumerate(strategies.items(), 1):
        row = [str(idx), sid, info["name"]]
        if show_desc:
            row.append(info["description"])
        table.add_row(*row)

    return table


def optimizer_list_table(
    optimizers: Dict[str, Dict[str, Any]],
    show_desc: bool = False,
) -> Table:
    table = Table(title="Optimizadores Disponibles", show_lines=True)
    table.add_column("#", style="dim", width=4)
    table.add_column("ID", style="cyan")
    table.add_column("Nombre", style="bold")
    if show_desc:
        table.add_column("Descripcion", style="italic", max_width=60)

    for idx, (oid, info) in enumerate(optimizers.items(), 1):
        row = [str(idx), oid, info["name"]]
        if show_desc:
            row.append(info["description"])
        table.add_row(*row)

    return table


def parameter_table(parameters: List[Dict[str, Any]]) -> Table:
    table = Table(title="Parametros", show_lines=True)
    table.add_column("Nombre", style="cyan")
    table.add_column("Tipo", style="green", width=6)
    table.add_column("Default", style="yellow", justify="right", width=8)
    table.add_column("Rango", style="dim", width=16)
    table.add_column("Descripcion", style="italic")

    for p in parameters:
        ptype = p.get("type", "")
        default = str(p.get("default", ""))
        range_str = ""
        if "min_value" in p and "max_value" in p:
            step = p.get("step", "")
            range_str = f"{p['min_value']} - {p['max_value']}"
            if step:
                range_str += f" (step {step})"
        table.add_row(
            p["name"],
            ptype,
            default,
            range_str,
            p.get("description", ""),
        )

    return table
