"""
trad cache - OHLCV cache management.
"""

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(no_args_is_help=True)
console = Console()


def _get_cache():
    try:
        from strategytrader.backtest_api import OHLCVCache
        return OHLCVCache()
    except ImportError:
        console.print("[red]Error: Modulo OHLCVCache no disponible.[/]")
        raise typer.Exit(1)


@app.command("stats")
def cache_stats():
    """Muestra estadisticas del cache OHLCV."""
    cache = _get_cache()
    s = cache.stats()

    table = Table(title="Cache OHLCV Stats")
    table.add_column("Metrica", style="cyan")
    table.add_column("Valor", style="bold", justify="right")

    table.add_row("Archivos", str(s.get("files", 0)))
    table.add_row("Tamano (MB)", str(s.get("size_mb", 0)))
    table.add_row("Hits", str(s.get("hits", 0)))
    table.add_row("Misses", str(s.get("misses", 0)))
    table.add_row("Hit Rate", s.get("hit_rate", "0%"))
    table.add_row("Directorio", s.get("cache_dir", "N/A"))

    console.print(table)


@app.command("clear")
def cache_clear():
    """Limpia el cache OHLCV del disco."""
    cache = _get_cache()
    count = cache.clear()
    console.print(f"[green]Cache limpiado: {count} archivos eliminados.[/]")


@app.command("list")
def cache_list():
    """Lista archivos en el cache OHLCV."""
    cache = _get_cache()
    cache_dir = cache._cache_dir

    if not cache_dir.exists():
        console.print("[yellow]Directorio de cache no existe.[/]")
        return

    files = sorted(cache_dir.glob("*.pkl"))
    if not files:
        console.print("[yellow]Cache vacio.[/]")
        return

    table = Table(title=f"Cache OHLCV ({cache_dir})")
    table.add_column("Archivo", style="cyan")
    table.add_column("Tamano", justify="right", style="green")

    for f in files:
        size = f.stat().st_size
        if size > 1_000_000:
            size_str = f"{size / 1_000_000:.1f} MB"
        elif size > 1_000:
            size_str = f"{size / 1_000:.1f} KB"
        else:
            size_str = f"{size} B"
        table.add_row(f.name, size_str)

    console.print(table)
