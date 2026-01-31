"""
Binance data downloader module.

This module provides functionality to download OHLCV data from Binance
public API. Unlike Yahoo Finance, Binance has no time limits for
historical data - you can download years of 1m/15m data.

No API key required for public market data.
"""

import time
from datetime import datetime
from typing import List, Optional

import pandas as pd
import requests


class BinanceDownloader:
    """
    Downloads OHLCV data from Binance public API.

    Features:
    - No API key required
    - No historical data limits (can download years of 1m data)
    - Automatic pagination for large requests
    - Rate limiting to avoid bans

    Example:
        >>> downloader = BinanceDownloader()
        >>>
        >>> # Download 1 year of 15m BTC data
        >>> df = downloader.download(
        ...     symbol="BTCUSDT",
        ...     start_date="2023-01-01",
        ...     end_date="2024-01-01",
        ...     interval="15m"
        ... )
        >>> print(f"Downloaded {len(df)} candles")
    """

    BASE_URL = "https://api.binance.com/api/v3"

    AVAILABLE_INTERVALS = [
        "1m", "3m", "5m", "15m", "30m",
        "1h", "2h", "4h", "6h", "8h", "12h",
        "1d", "3d", "1w", "1M"
    ]

    # Milliseconds per interval (for pagination calculation)
    INTERVAL_MS = {
        "1m": 60_000,
        "3m": 180_000,
        "5m": 300_000,
        "15m": 900_000,
        "30m": 1_800_000,
        "1h": 3_600_000,
        "2h": 7_200_000,
        "4h": 14_400_000,
        "6h": 21_600_000,
        "8h": 28_800_000,
        "12h": 43_200_000,
        "1d": 86_400_000,
        "3d": 259_200_000,
        "1w": 604_800_000,
        "1M": 2_592_000_000,
    }

    # Popular symbol mappings (convenience)
    SYMBOL_ALIASES = {
        "BTC": "BTCUSDT",
        "ETH": "ETHUSDT",
        "SOL": "SOLUSDT",
        "BNB": "BNBUSDT",
        "XRP": "XRPUSDT",
        "ADA": "ADAUSDT",
        "DOGE": "DOGEUSDT",
        "DOT": "DOTUSDT",
        "MATIC": "MATICUSDT",
        "LINK": "LINKUSDT",
        "AVAX": "AVAXUSDT",
        "UNI": "UNIUSDT",
        "ATOM": "ATOMUSDT",
        "LTC": "LTCUSDT",
    }

    def __init__(self, rate_limit_pause: float = 0.1):
        """
        Initialize the Binance downloader.

        Args:
            rate_limit_pause: Seconds to wait between API requests (default 0.1)
        """
        self.rate_limit_pause = rate_limit_pause
        self.session = requests.Session()

    def _resolve_symbol(self, symbol: str) -> str:
        """Resolve symbol alias to Binance format."""
        symbol_upper = symbol.upper()
        return self.SYMBOL_ALIASES.get(symbol_upper, symbol_upper)

    def _to_timestamp_ms(self, date_str: str) -> int:
        """Convert date string to milliseconds timestamp."""
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        return int(dt.timestamp() * 1000)

    def _fetch_klines(
        self,
        symbol: str,
        interval: str,
        start_time: int,
        end_time: int,
        limit: int = 1000
    ) -> List[list]:
        """Fetch klines from Binance API."""
        url = f"{self.BASE_URL}/klines"
        params = {
            "symbol": symbol,
            "interval": interval,
            "startTime": start_time,
            "endTime": end_time,
            "limit": limit
        }

        response = self.session.get(url, params=params)
        response.raise_for_status()

        return response.json()

    def download(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        interval: str = "1d",
        show_progress: bool = True
    ) -> pd.DataFrame:
        """
        Download OHLCV data from Binance.

        Args:
            symbol: Trading pair (e.g., "BTCUSDT", "BTC", "ETHUSDT")
                   Common symbols like "BTC" are auto-converted to "BTCUSDT"
            start_date: Start date in format "YYYY-MM-DD"
            end_date: End date in format "YYYY-MM-DD"
            interval: Candle interval (1m, 5m, 15m, 1h, 4h, 1d, etc.)
            show_progress: Print download progress

        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume

        Raises:
            ValueError: If interval is not valid or no data is returned
            requests.HTTPError: If API request fails
        """
        if interval not in self.AVAILABLE_INTERVALS:
            raise ValueError(
                f"Invalid interval '{interval}'. "
                f"Available: {self.AVAILABLE_INTERVALS}"
            )

        symbol = self._resolve_symbol(symbol)
        start_ms = self._to_timestamp_ms(start_date)
        end_ms = self._to_timestamp_ms(end_date)

        all_klines = []
        current_start = start_ms

        # Calculate expected candles for progress
        interval_ms = self.INTERVAL_MS[interval]
        expected_candles = (end_ms - start_ms) // interval_ms

        if show_progress:
            print(f"[Binance] Downloading {symbol} {interval} "
                  f"from {start_date} to {end_date}...")

        while current_start < end_ms:
            try:
                klines = self._fetch_klines(
                    symbol=symbol,
                    interval=interval,
                    start_time=current_start,
                    end_time=end_ms,
                    limit=1000
                )

                if not klines:
                    break

                all_klines.extend(klines)

                # Move to next batch
                last_open_time = klines[-1][0]
                current_start = last_open_time + interval_ms

                if show_progress:
                    progress = min(100, len(all_klines) * 100 // max(1, expected_candles))
                    print(f"\r  Progress: {len(all_klines)} candles ({progress}%)", end="")

                # Rate limiting
                time.sleep(self.rate_limit_pause)

            except requests.HTTPError as e:
                if e.response.status_code == 429:
                    # Rate limited, wait and retry
                    print("\n  Rate limited, waiting 60s...")
                    time.sleep(60)
                    continue
                raise

        if show_progress:
            print()  # New line after progress

        if not all_klines:
            raise ValueError(
                f"No data returned for symbol '{symbol}' "
                f"from {start_date} to {end_date}"
            )

        # Convert to DataFrame
        df = pd.DataFrame(all_klines, columns=[
            "timestamp", "open", "high", "low", "close", "volume",
            "close_time", "quote_volume", "trades",
            "taker_buy_base", "taker_buy_quote", "ignore"
        ])

        # Keep only OHLCV columns
        df = df[["timestamp", "open", "high", "low", "close", "volume"]]

        # Convert types
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
        for col in ["open", "high", "low", "close", "volume"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        # Remove duplicates and sort
        df = df.drop_duplicates(subset=["timestamp"])
        df = df.sort_values("timestamp").reset_index(drop=True)

        if show_progress:
            print(f"[Binance] Downloaded {len(df)} candles")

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
            symbol: Trading pair (e.g., "BTCUSDT", "BTC")
            start_date: Start date in format "YYYY-MM-DD"
            end_date: End date in format "YYYY-MM-DD"
            interval: Candle interval
            output_dir: Directory to save the CSV file

        Returns:
            Path to the saved CSV file
        """
        import os

        df = self.download(symbol, start_date, end_date, interval)

        os.makedirs(output_dir, exist_ok=True)

        resolved_symbol = self._resolve_symbol(symbol)
        filename = f"{resolved_symbol}_{interval}_{start_date}_{end_date}.csv"
        filepath = os.path.join(output_dir, filename)

        df.to_csv(filepath, index=False)

        return filepath

    def get_available_symbols(self) -> List[str]:
        """
        Get list of available trading pairs from Binance.

        Returns:
            List of symbol strings (e.g., ["BTCUSDT", "ETHUSDT", ...])
        """
        url = f"{self.BASE_URL}/exchangeInfo"
        response = self.session.get(url)
        response.raise_for_status()

        data = response.json()
        symbols = [s["symbol"] for s in data["symbols"] if s["status"] == "TRADING"]

        return sorted(symbols)

    def search_symbols(self, query: str) -> List[str]:
        """
        Search for trading pairs matching a query.

        Args:
            query: Search string (e.g., "BTC", "ETH")

        Returns:
            List of matching symbols
        """
        all_symbols = self.get_available_symbols()
        query_upper = query.upper()

        return [s for s in all_symbols if query_upper in s]

    @classmethod
    def get_available_intervals(cls) -> List[str]:
        """Get list of available candle intervals."""
        return cls.AVAILABLE_INTERVALS.copy()

    def validate_symbol(self, symbol: str) -> bool:
        """
        Check if a symbol exists on Binance.

        Args:
            symbol: Trading pair to validate

        Returns:
            True if symbol exists and is trading
        """
        resolved = self._resolve_symbol(symbol)
        try:
            symbols = self.get_available_symbols()
            return resolved in symbols
        except Exception:
            return False
