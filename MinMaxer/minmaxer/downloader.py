"""
Yahoo Finance data downloader module.

This module provides functionality to download OHLCV data from Yahoo Finance
and save it to CSV files.
"""

import os
from typing import List, Optional

import pandas as pd
import yfinance as yf


class YahooDownloader:
    """Downloads OHLCV data from Yahoo Finance."""

    AVAILABLE_INTERVALS = [
        "1m", "2m", "5m", "15m", "30m", "60m", "90m",
        "1h", "1d", "5d", "1wk", "1mo", "3mo"
    ]

    INTERVAL_MAX_PERIODS = {
        "1m": "7d",
        "2m": "60d",
        "5m": "60d",
        "15m": "60d",
        "30m": "60d",
        "60m": "730d",
        "90m": "60d",
        "1h": "730d",
        "1d": "max",
        "5d": "max",
        "1wk": "max",
        "1mo": "max",
        "3mo": "max"
    }

    def download(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        interval: str = "1d"
    ) -> pd.DataFrame:
        """
        Download OHLCV data from Yahoo Finance.

        Args:
            symbol: Yahoo Finance symbol (e.g., "AAPL", "BTC-USD", "^GSPC")
            start_date: Start date in format "YYYY-MM-DD"
            end_date: End date in format "YYYY-MM-DD"
            interval: Data interval (1m, 5m, 15m, 30m, 1h, 1d, 1wk, 1mo)

        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume

        Raises:
            ValueError: If interval is not valid or no data is returned
        """
        if interval not in self.AVAILABLE_INTERVALS:
            raise ValueError(
                f"Invalid interval '{interval}'. "
                f"Available: {self.AVAILABLE_INTERVALS}"
            )

        ticker = yf.Ticker(symbol)
        df = ticker.history(start=start_date, end=end_date, interval=interval)

        if df.empty:
            raise ValueError(
                f"No data returned for symbol '{symbol}' "
                f"from {start_date} to {end_date}"
            )

        df = df.reset_index()

        if "Datetime" in df.columns:
            df = df.rename(columns={"Datetime": "timestamp"})
        elif "Date" in df.columns:
            df = df.rename(columns={"Date": "timestamp"})

        df.columns = df.columns.str.lower()

        columns_to_keep = ["timestamp", "open", "high", "low", "close", "volume"]
        df = df[[col for col in columns_to_keep if col in df.columns]]

        if "timestamp" in df.columns:
            if df["timestamp"].dt.tz is not None:
                df["timestamp"] = df["timestamp"].dt.tz_localize(None)

        return df

    def download_to_csv(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        interval: str = "1d",
        output_dir: str = "downloads/"
    ) -> str:
        """
        Download OHLCV data and save to CSV file.

        Args:
            symbol: Yahoo Finance symbol
            start_date: Start date in format "YYYY-MM-DD"
            end_date: End date in format "YYYY-MM-DD"
            interval: Data interval
            output_dir: Directory to save the CSV file

        Returns:
            Path to the saved CSV file
        """
        df = self.download(symbol, start_date, end_date, interval)

        os.makedirs(output_dir, exist_ok=True)

        safe_symbol = symbol.replace("^", "").replace("=", "_").replace("-", "_")
        filename = f"{safe_symbol}_{interval}_{start_date}_{end_date}.csv"
        filepath = os.path.join(output_dir, filename)

        df.to_csv(filepath, index=False)

        return filepath

    @classmethod
    def get_available_intervals(cls) -> List[str]:
        """
        Get list of available data intervals.

        Returns:
            List of interval strings
        """
        return cls.AVAILABLE_INTERVALS.copy()

    @classmethod
    def get_interval_max_period(cls, interval: str) -> str:
        """
        Get maximum historical period for a given interval.

        Args:
            interval: Data interval

        Returns:
            Maximum period string (e.g., "7d", "60d", "730d", "max")
        """
        return cls.INTERVAL_MAX_PERIODS.get(interval, "unknown")

    def validate_symbol(self, symbol: str) -> bool:
        """
        Validate if a symbol exists in Yahoo Finance.

        Args:
            symbol: Yahoo Finance symbol to validate

        Returns:
            True if symbol exists, False otherwise
        """
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            return info is not None and "symbol" in info
        except Exception:
            return False

    def get_symbol_info(self, symbol: str) -> Optional[dict]:
        """
        Get basic information about a symbol.

        Args:
            symbol: Yahoo Finance symbol

        Returns:
            Dictionary with symbol info or None if not found
        """
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            return {
                "symbol": info.get("symbol"),
                "name": info.get("longName") or info.get("shortName"),
                "type": info.get("quoteType"),
                "currency": info.get("currency"),
                "exchange": info.get("exchange")
            }
        except Exception:
            return None
