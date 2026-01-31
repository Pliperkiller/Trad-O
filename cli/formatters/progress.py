"""Rich progress bar for downloads."""

from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn


def download_progress() -> Progress:
    return Progress(
        SpinnerColumn(),
        TextColumn("[bold blue]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
    )
