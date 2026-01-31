"""
MinMax processing pipeline module.

This module orchestrates the complete flow from download to detection to export.
"""

import os
from typing import List, Optional

import pandas as pd

from .detector import ExtremesDetector, StrategyType
from .downloader import YahooDownloader


class MinMaxProcessor:
    """
    Orchestrates download → detection → export pipeline.

    Provides a high-level interface to process symbols from Yahoo Finance
    and generate CSV files with detected extremes.
    """

    def __init__(
        self,
        downloader: Optional[YahooDownloader] = None,
        detector: Optional[ExtremesDetector] = None
    ):
        """
        Initialize the processor.

        Args:
            downloader: YahooDownloader instance (creates default if None)
            detector: ExtremesDetector instance (creates default if None)
        """
        self.downloader = downloader or YahooDownloader()
        self.detector = detector or ExtremesDetector()

    def process(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        interval: str = "1d",
        column: str = "close",
        output_dir: str = "output/",
        save_raw: bool = False,
        raw_dir: str = "downloads/"
    ) -> str:
        """
        Process a symbol from download to export.

        Args:
            symbol: Yahoo Finance symbol
            start_date: Start date "YYYY-MM-DD"
            end_date: End date "YYYY-MM-DD"
            interval: Data interval
            column: Column to analyze for extremes
            output_dir: Directory for processed output
            save_raw: If True, also save raw downloaded data
            raw_dir: Directory for raw downloads

        Returns:
            Path to the processed CSV file
        """
        df = self.downloader.download(symbol, start_date, end_date, interval)

        if save_raw:
            os.makedirs(raw_dir, exist_ok=True)
            safe_symbol = symbol.replace("^", "").replace("=", "_").replace("-", "_")
            raw_filename = f"{safe_symbol}_{interval}_{start_date}_{end_date}_raw.csv"
            raw_path = os.path.join(raw_dir, raw_filename)
            df.to_csv(raw_path, index=False)

        result = self.detector.detect(df, column=column)

        os.makedirs(output_dir, exist_ok=True)
        safe_symbol = symbol.replace("^", "").replace("=", "_").replace("-", "_")

        strategy_suffix = "trend" if self.detector.strategy_type == StrategyType.TREND_FOLLOWING else "range"
        filename = f"{safe_symbol}_{interval}_{start_date}_{end_date}_{strategy_suffix}.csv"
        filepath = os.path.join(output_dir, filename)

        result.to_csv(filepath, index=False)

        return filepath

    def process_from_csv(
        self,
        input_path: str,
        column: str = "close",
        output_dir: str = "output/"
    ) -> str:
        """
        Process an existing CSV file.

        Args:
            input_path: Path to input CSV with OHLCV data
            column: Column to analyze for extremes
            output_dir: Directory for processed output

        Returns:
            Path to the processed CSV file
        """
        df = pd.read_csv(input_path)

        if "timestamp" not in df.columns and "date" in df.columns:
            df = df.rename(columns={"date": "timestamp"})

        result = self.detector.detect(df, column=column)

        os.makedirs(output_dir, exist_ok=True)

        input_filename = os.path.splitext(os.path.basename(input_path))[0]
        strategy_suffix = "trend" if self.detector.strategy_type == StrategyType.TREND_FOLLOWING else "range"
        filename = f"{input_filename}_{strategy_suffix}_processed.csv"
        filepath = os.path.join(output_dir, filename)

        result.to_csv(filepath, index=False)

        return filepath

    def batch_process(
        self,
        symbols: List[str],
        start_date: str,
        end_date: str,
        interval: str = "1d",
        column: str = "close",
        output_dir: str = "output/",
        save_raw: bool = False,
        raw_dir: str = "downloads/",
        continue_on_error: bool = True
    ) -> dict:
        """
        Process multiple symbols in batch.

        Args:
            symbols: List of Yahoo Finance symbols
            start_date: Start date "YYYY-MM-DD"
            end_date: End date "YYYY-MM-DD"
            interval: Data interval
            column: Column to analyze for extremes
            output_dir: Directory for processed output
            save_raw: If True, also save raw downloaded data
            raw_dir: Directory for raw downloads
            continue_on_error: If True, continue processing on errors

        Returns:
            Dictionary with 'success' (list of paths) and 'errors' (list of error dicts)
        """
        results = {
            "success": [],
            "errors": []
        }

        for symbol in symbols:
            try:
                filepath = self.process(
                    symbol=symbol,
                    start_date=start_date,
                    end_date=end_date,
                    interval=interval,
                    column=column,
                    output_dir=output_dir,
                    save_raw=save_raw,
                    raw_dir=raw_dir
                )
                results["success"].append({
                    "symbol": symbol,
                    "path": filepath
                })
            except Exception as e:
                error_info = {
                    "symbol": symbol,
                    "error": str(e)
                }
                results["errors"].append(error_info)

                if not continue_on_error:
                    raise

        return results

    def compare_strategies(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        interval: str = "1d",
        column: str = "close",
        window: int = 5,
        zigzag_threshold: float = 0.05
    ) -> dict:
        """
        Compare both detection strategies on the same data.

        Args:
            symbol: Yahoo Finance symbol
            start_date: Start date "YYYY-MM-DD"
            end_date: End date "YYYY-MM-DD"
            interval: Data interval
            column: Column to analyze
            window: Window for range trading (argrelextrema)
            zigzag_threshold: Threshold for trend following (zigzag)

        Returns:
            Dictionary with comparison results
        """
        df = self.downloader.download(symbol, start_date, end_date, interval)

        range_detector = ExtremesDetector(
            strategy_type=StrategyType.RANGE_TRADING,
            window=window
        )
        range_result = range_detector.detect(df, column=column)
        range_stats = range_detector.get_statistics(range_result)

        trend_detector = ExtremesDetector(
            strategy_type=StrategyType.TREND_FOLLOWING,
            zigzag_threshold=zigzag_threshold
        )
        trend_result = trend_detector.detect(df, column=column)
        trend_stats = trend_detector.get_statistics(trend_result)

        return {
            "symbol": symbol,
            "period": f"{start_date} to {end_date}",
            "interval": interval,
            "total_rows": len(df),
            "range_trading": {
                "params": {"window": window},
                "stats": range_stats,
                "data": range_result
            },
            "trend_following": {
                "params": {"zigzag_threshold": zigzag_threshold},
                "stats": trend_stats,
                "data": trend_result
            }
        }
