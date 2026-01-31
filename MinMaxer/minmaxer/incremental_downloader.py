"""
Incremental data downloader module.

This module provides functionality to download and accumulate OHLCV data
incrementally over time, overcoming Yahoo Finance's limitations for
intraday data (e.g., 60 days for 15m, 730 days for 1h).

The IncrementalDownloader stores data locally in CSV files and only
downloads new data that isn't already cached, allowing you to build
historical intraday datasets over time.
"""

import os
import json
from datetime import datetime, timedelta
from typing import Optional, Tuple, List, Dict
from dataclasses import dataclass, asdict

import pandas as pd

from .downloader import YahooDownloader


@dataclass
class CacheMetadata:
    """Metadata for cached symbol data."""
    symbol: str
    interval: str
    first_timestamp: str
    last_timestamp: str
    total_candles: int
    last_updated: str


class IncrementalDownloader:
    """
    Downloads and accumulates OHLCV data incrementally.

    This class manages a local cache of market data, allowing you to:
    - Build historical intraday datasets over time
    - Only download new data (avoids redundant API calls)
    - Automatically merge new data with existing cache
    - Update cached data to include the latest candles

    Example:
        >>> downloader = IncrementalDownloader(cache_dir="./market_data")
        >>>
        >>> # First run: downloads available data (last 60 days for 15m)
        >>> df = downloader.update("AAPL", "15m")
        >>> print(f"Downloaded {len(df)} candles")
        >>>
        >>> # A week later: only downloads new candles
        >>> df = downloader.update("AAPL", "15m")
        >>> print(f"Now have {len(df)} total candles")
        >>>
        >>> # Get specific date range from cache
        >>> df = downloader.get_data("AAPL", "15m", "2025-12-01", "2025-12-15")
    """

    # Maximum lookback periods for each interval (Yahoo Finance limits)
    INTERVAL_MAX_DAYS = {
        "1m": 7,
        "2m": 60,
        "5m": 60,
        "15m": 60,
        "30m": 60,
        "60m": 730,
        "90m": 60,
        "1h": 730,
        "1d": 10000,  # Effectively unlimited
        "5d": 10000,
        "1wk": 10000,
        "1mo": 10000,
        "3mo": 10000
    }

    def __init__(self, cache_dir: str = "./market_data"):
        """
        Initialize the incremental downloader.

        Args:
            cache_dir: Directory to store cached data files
        """
        self.cache_dir = cache_dir
        self.downloader = YahooDownloader()
        self._ensure_cache_dir()

    def _ensure_cache_dir(self) -> None:
        """Create cache directory if it doesn't exist."""
        os.makedirs(self.cache_dir, exist_ok=True)

    def _get_cache_path(self, symbol: str, interval: str) -> str:
        """Get the path to the cache file for a symbol/interval pair."""
        safe_symbol = symbol.replace("^", "IDX_").replace("=", "_").replace("-", "_")
        return os.path.join(self.cache_dir, f"{safe_symbol}_{interval}.csv")

    def _get_metadata_path(self, symbol: str, interval: str) -> str:
        """Get the path to the metadata file for a symbol/interval pair."""
        safe_symbol = symbol.replace("^", "IDX_").replace("=", "_").replace("-", "_")
        return os.path.join(self.cache_dir, f"{safe_symbol}_{interval}_meta.json")

    def _load_cached_data(self, symbol: str, interval: str) -> Optional[pd.DataFrame]:
        """Load cached data from disk if it exists."""
        cache_path = self._get_cache_path(symbol, interval)
        if os.path.exists(cache_path):
            df = pd.read_csv(cache_path, parse_dates=["timestamp"])
            return df
        return None

    def _save_cached_data(self, df: pd.DataFrame, symbol: str, interval: str) -> None:
        """Save data to cache file."""
        cache_path = self._get_cache_path(symbol, interval)
        df.to_csv(cache_path, index=False)

        # Update metadata
        metadata = CacheMetadata(
            symbol=symbol,
            interval=interval,
            first_timestamp=str(df["timestamp"].min()),
            last_timestamp=str(df["timestamp"].max()),
            total_candles=len(df),
            last_updated=datetime.now().isoformat()
        )
        metadata_path = self._get_metadata_path(symbol, interval)
        with open(metadata_path, "w") as f:
            json.dump(asdict(metadata), f, indent=2)

    def _load_metadata(self, symbol: str, interval: str) -> Optional[CacheMetadata]:
        """Load metadata for cached data."""
        metadata_path = self._get_metadata_path(symbol, interval)
        if os.path.exists(metadata_path):
            with open(metadata_path, "r") as f:
                data = json.load(f)
                return CacheMetadata(**data)
        return None

    def _merge_dataframes(self, old_df: pd.DataFrame, new_df: pd.DataFrame) -> pd.DataFrame:
        """Merge old and new data, removing duplicates."""
        combined = pd.concat([old_df, new_df], ignore_index=True)
        combined = combined.drop_duplicates(subset=["timestamp"], keep="last")
        combined = combined.sort_values("timestamp").reset_index(drop=True)
        return combined

    def _download_with_period(self, symbol: str, interval: str, period: str) -> pd.DataFrame:
        """Download using period parameter instead of date range."""
        import yfinance as yf

        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period, interval=interval)

        if df.empty:
            raise ValueError(f"No data returned for symbol '{symbol}' with period '{period}'")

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

    def update(self, symbol: str, interval: str) -> pd.DataFrame:
        """
        Update cached data with the latest available candles.

        This method:
        1. Loads existing cached data (if any)
        2. Determines the date range to download
        3. Downloads only new data from Yahoo Finance
        4. Merges new data with existing cache
        5. Saves updated cache to disk

        Args:
            symbol: Yahoo Finance symbol (e.g., "AAPL", "BTC-USD")
            interval: Data interval (e.g., "15m", "1h", "1d")

        Returns:
            DataFrame with all cached data (old + new)
        """
        cached_df = self._load_cached_data(symbol, interval)
        today = datetime.now()

        max_days = self.INTERVAL_MAX_DAYS.get(interval, 60)

        if cached_df is not None and len(cached_df) > 0:
            last_cached = pd.to_datetime(cached_df["timestamp"].max())
            # Start from last cached date (with small overlap for safety)
            start_date = (last_cached - timedelta(days=1)).strftime("%Y-%m-%d")
            end_date = (today + timedelta(days=1)).strftime("%Y-%m-%d")
            use_period = False
        else:
            # No cache, use period parameter (more reliable for initial download)
            cached_df = pd.DataFrame()
            use_period = True
            period = f"{max_days}d"

        try:
            if use_period:
                new_df = self._download_with_period(symbol, interval, period)
            else:
                new_df = self.downloader.download(
                    symbol=symbol,
                    start_date=start_date,
                    end_date=end_date,
                    interval=interval
                )

            if len(cached_df) > 0:
                combined_df = self._merge_dataframes(cached_df, new_df)
            else:
                combined_df = new_df

            self._save_cached_data(combined_df, symbol, interval)

            new_candles = len(combined_df) - len(cached_df)
            print(f"[{symbol}/{interval}] Downloaded {new_candles} new candles. "
                  f"Total: {len(combined_df)} candles")

            return combined_df

        except ValueError as e:
            if "No data returned" in str(e) and len(cached_df) > 0:
                print(f"[{symbol}/{interval}] No new data available. "
                      f"Cache contains {len(cached_df)} candles")
                return cached_df
            raise

    def get_data(
        self,
        symbol: str,
        interval: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        auto_update: bool = True
    ) -> pd.DataFrame:
        """
        Get data for a symbol, optionally filtering by date range.

        Args:
            symbol: Yahoo Finance symbol
            interval: Data interval
            start_date: Optional start date filter (YYYY-MM-DD)
            end_date: Optional end date filter (YYYY-MM-DD)
            auto_update: If True, update cache before returning data

        Returns:
            DataFrame with OHLCV data

        Raises:
            ValueError: If no data is available for the symbol
        """
        if auto_update:
            df = self.update(symbol, interval)
        else:
            df = self._load_cached_data(symbol, interval)
            if df is None:
                raise ValueError(
                    f"No cached data for {symbol}/{interval}. "
                    f"Run update() first or set auto_update=True"
                )

        if start_date:
            start_dt = pd.to_datetime(start_date)
            df = df[df["timestamp"] >= start_dt]

        if end_date:
            end_dt = pd.to_datetime(end_date)
            df = df[df["timestamp"] <= end_dt]

        result = df.reset_index(drop=True)
        if not isinstance(result, pd.DataFrame):
            result = pd.DataFrame(result)
        return result

    def get_available_range(self, symbol: str, interval: str) -> Optional[Tuple[str, str]]:
        """
        Get the date range of cached data for a symbol.

        Args:
            symbol: Yahoo Finance symbol
            interval: Data interval

        Returns:
            Tuple of (first_date, last_date) or None if no cache exists
        """
        metadata = self._load_metadata(symbol, interval)
        if metadata:
            return (metadata.first_timestamp, metadata.last_timestamp)
        return None

    def get_cache_info(self, symbol: str, interval: str) -> Optional[Dict]:
        """
        Get detailed information about cached data.

        Args:
            symbol: Yahoo Finance symbol
            interval: Data interval

        Returns:
            Dictionary with cache metadata or None if no cache exists
        """
        metadata = self._load_metadata(symbol, interval)
        if metadata:
            return asdict(metadata)
        return None

    def list_cached_symbols(self) -> List[Dict]:
        """
        List all cached symbols and their metadata.

        Returns:
            List of dictionaries with cache metadata for each symbol/interval
        """
        cached = []
        if not os.path.exists(self.cache_dir):
            return cached

        for filename in os.listdir(self.cache_dir):
            if filename.endswith("_meta.json"):
                filepath = os.path.join(self.cache_dir, filename)
                with open(filepath, "r") as f:
                    metadata = json.load(f)
                    cached.append(metadata)

        return cached

    def delete_cache(self, symbol: str, interval: str) -> bool:
        """
        Delete cached data for a symbol/interval pair.

        Args:
            symbol: Yahoo Finance symbol
            interval: Data interval

        Returns:
            True if cache was deleted, False if it didn't exist
        """
        cache_path = self._get_cache_path(symbol, interval)
        metadata_path = self._get_metadata_path(symbol, interval)

        deleted = False
        if os.path.exists(cache_path):
            os.remove(cache_path)
            deleted = True
        if os.path.exists(metadata_path):
            os.remove(metadata_path)
            deleted = True

        return deleted

    def clear_all_cache(self) -> int:
        """
        Delete all cached data.

        Returns:
            Number of files deleted
        """
        if not os.path.exists(self.cache_dir):
            return 0

        count = 0
        for filename in os.listdir(self.cache_dir):
            filepath = os.path.join(self.cache_dir, filename)
            if os.path.isfile(filepath):
                os.remove(filepath)
                count += 1

        return count
