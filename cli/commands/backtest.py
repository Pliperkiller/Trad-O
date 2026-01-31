"""
trad backtest - Run backtests from the CLI without starting FastAPI.
"""

from pathlib import Path

import typer
from rich.console import Console

app = typer.Typer(no_args_is_help=True)
console = Console()


@app.command("run")
def run_backtest(
    strategy_id: str = typer.Option(..., "--strategy", "-s", help="ID de la estrategia a usar."),
    data: Path = typer.Option(..., "--data", "-d", help="Archivo CSV con datos OHLCV."),
    initial_capital: float = typer.Option(10000.0, "--capital", "-c", help="Capital inicial."),
    commission: float = typer.Option(0.1, "--commission", help="Comision por trade (%)."),
):
    """Ejecuta un backtest local (sin necesidad de FastAPI)."""
    if not data.exists():
        console.print(f"[red]Archivo no encontrado: {data}[/]")
        raise typer.Exit(1)

    try:
        import pandas as pd
        from strategytrader.strategy.base import StrategyConfig
        from cli.registry.strategy_registry import get_strategy
    except ImportError as e:
        console.print(f"[red]Error importando modulos: {e}[/]")
        raise typer.Exit(1)

    info = get_strategy(strategy_id)
    if info is None:
        console.print(f"[red]Estrategia '{strategy_id}' no encontrada.[/]")
        raise typer.Exit(1)

    console.print(f"[bold]Backtest:[/] {info['name']}")
    console.print(f"  Datos: {data}")
    console.print(f"  Capital: ${initial_capital:,.2f} | Comision: {commission}%")

    try:
        df = pd.read_csv(str(data), parse_dates=["timestamp"])
        if "timestamp" in df.columns:
            df.set_index("timestamp", inplace=True)
    except Exception as e:
        console.print(f"[red]Error leyendo CSV: {e}[/]")
        raise typer.Exit(1)

    config = StrategyConfig(
        initial_capital=initial_capital,
        commission=commission / 100,
    )

    strategy_class = info["class"]
    strategy = strategy_class(config=config)
    strategy.data = df.copy()

    console.print("[dim]Ejecutando backtest...[/]")
    try:
        result = strategy.backtest()
    except Exception as e:
        console.print(f"[red]Error en backtest: {e}[/]")
        raise typer.Exit(1)

    metrics = strategy.get_performance_metrics()

    console.print("\n[bold green]Resultados:[/]")
    console.print(f"  Total Return:    {metrics.get('total_return_pct', 0):.2f}%")
    console.print(f"  Total PnL:       ${metrics.get('total_pnl', 0):,.2f}")
    console.print(f"  Total Trades:    {metrics.get('total_trades', 0)}")
    console.print(f"  Win Rate:        {metrics.get('win_rate', 0):.1f}%")
    console.print(f"  Profit Factor:   {metrics.get('profit_factor', 0):.2f}")
    console.print(f"  Max Drawdown:    {metrics.get('max_drawdown_pct', 0):.2f}%")
    console.print(f"  Sharpe Ratio:    {metrics.get('sharpe_ratio', 0):.2f}")
    console.print(f"  Sortino Ratio:   {metrics.get('sortino_ratio', 0):.2f}")
