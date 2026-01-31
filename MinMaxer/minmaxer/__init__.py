"""
MinMaxer - Framework for detecting relative maxima and minima in financial data.

This package provides tools to:
1. Download OHLCV data from Yahoo Finance
2. Detect relative maxima and minima using different strategies
3. Export results to CSV with labeled signals

Main classes:
    - YahooDownloader: Downloads market data from Yahoo Finance
    - ExtremesDetector: Detects relative maxima and minima
    - MinMaxProcessor: Orchestrates the complete pipeline
    - StrategyType: Enum for detection strategy selection

Usage:
    from minmaxer import YahooDownloader, ExtremesDetector, MinMaxProcessor, StrategyType

    # Quick processing
    processor = MinMaxProcessor()
    output_path = processor.process("AAPL", "2023-01-01", "2024-01-01")

    # Custom configuration
    from minmaxer import ExtremesDetector, StrategyType
    detector = ExtremesDetector(
        strategy_type=StrategyType.TREND_FOLLOWING,
        zigzag_threshold=0.05
    )
    processor = MinMaxProcessor(detector=detector)
    output_path = processor.process("BTC-USD", "2023-01-01", "2024-01-01")
"""

from .downloader import YahooDownloader
from .incremental_downloader import IncrementalDownloader
from .binance_downloader import BinanceDownloader
from .detector import ExtremesDetector, StrategyType
from .processor import MinMaxProcessor
from .symbols_glossary import (
    GLOSSARY,
    POPULAR_SYMBOLS,
    search_symbol,
    get_category_symbols,
    get_available_categories,
    get_popular_symbols,
    print_glossary
)

__version__ = "1.0.0"
__author__ = "Trad-O"

__all__ = [
    # Main classes
    "YahooDownloader",
    "IncrementalDownloader",
    "BinanceDownloader",
    "ExtremesDetector",
    "MinMaxProcessor",
    "StrategyType",
    # Glossary
    "GLOSSARY",
    "POPULAR_SYMBOLS",
    "search_symbol",
    "get_category_symbols",
    "get_available_categories",
    "get_popular_symbols",
    "print_glossary",
]
