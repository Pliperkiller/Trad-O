"""
trad download - OHLCV data download commands.
"""

from pathlib import Path

import typer
from rich.console import Console

app = typer.Typer(invoke_without_command=True)
console = Console()


@app.callback(invoke_without_command=True)
def download(
    asset: str = typer.Argument(..., help="Par de trading (ej: BTC/USDT)."),
    start: str = typer.Option(..., "--start", "-s", help="Fecha inicio (YYYY-MM-DD)."),
    end: str = typer.Option(..., "--end", "-e", help="Fecha fin (YYYY-MM-DD)."),
    time: str = typer.Option(..., "--time", "-t", help="Timeframe (1m, 5m, 15m, 1h, 4h, 1d)."),
    folder: Path = typer.Option(
        ".", "--folder", "-f", help="Directorio destino para el CSV.",
    ),
    exchange: str = typer.Option(
        "binance", "--exchange", "-x", help="Exchange a usar (binance, kraken, etc.).",
    ),
):
    """Descarga datos OHLCV de un exchange."""
    try:
        from optimus.data.downloader import OHLCVDownloader
    except ImportError:
        console.print("[red]Error: Modulo optimus.data.downloader no disponible.[/]")
        console.print("Verifica que Optimus este instalado correctamente.")
        raise typer.Exit(1)

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    safe_symbol = asset.replace("/", "_")
    filename = f"{safe_symbol}_{time}.csv"
    filepath = folder / filename

    console.print(f"[bold]Descargando[/] {asset} {time} desde {exchange}")
    console.print(f"  Rango: {start} -> {end}")
    console.print(f"  Destino: {filepath}")

    try:
        downloader = OHLCVDownloader(exchange)
        df = downloader.download(asset, time, start, end, progress=True)

        if df.empty:
            console.print("[yellow]No se obtuvieron datos para el rango solicitado.[/]")
            raise typer.Exit(1)

        downloader.save(df, str(filepath))
        console.print(f"[green]Descarga completada: {len(df):,} velas guardadas en {filepath}[/]")
    except ValueError as e:
        console.print(f"[red]Error de parametros: {e}[/]")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Error durante la descarga: {e}[/]")
        raise typer.Exit(1)
