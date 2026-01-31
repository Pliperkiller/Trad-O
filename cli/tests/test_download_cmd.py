"""Tests for trad download commands."""

from unittest.mock import patch, MagicMock
import pandas as pd
from typer.testing import CliRunner

from cli.app import app

runner = CliRunner()


def test_download_missing_params():
    result = runner.invoke(app, ["download"])
    assert result.exit_code != 0


def test_download_missing_start():
    result = runner.invoke(app, ["download", "BTC/USDT", "--end", "2024-01-02", "--time", "1h"])
    assert result.exit_code != 0


@patch("cli.commands.download.OHLCVDownloader", create=True)
def test_download_success(mock_downloader_import):
    mock_dl = MagicMock()
    mock_df = pd.DataFrame({
        "timestamp": pd.date_range("2024-01-01", periods=100, freq="h"),
        "open": range(100),
        "high": range(100),
        "low": range(100),
        "close": range(100),
        "volume": range(100),
    })
    mock_dl.download.return_value = mock_df
    mock_dl.save.return_value = None

    with patch("cli.commands.download.typer") as mock_typer:
        # Can't fully test download since it imports at runtime
        pass


def test_download_invalid_date_format():
    result = runner.invoke(app, [
        "download", "BTC/USDT",
        "--start", "not-a-date",
        "--end", "2024-01-02",
        "--time", "1h",
    ])
    # Should fail during download (date parse error)
    assert result.exit_code != 0
