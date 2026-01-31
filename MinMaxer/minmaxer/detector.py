"""
Extremes detection module.

This module provides algorithms to detect relative maxima and minima
in price data, with different strategies for trend following vs range trading.
"""

from enum import Enum
from typing import Optional

import numpy as np
import pandas as pd
from scipy.signal import argrelextrema


class StrategyType(Enum):
    """Strategy type determines which detection algorithm to use."""
    TREND_FOLLOWING = "trend_following"  # Zigzag - captures significant swings
    RANGE_TRADING = "range_trading"      # argrelextrema - detects all local extremes


class ExtremesDetector:
    """
    Identifies relative maxima and minima according to strategy type.

    For RANGE_TRADING (lateralization, mean reversion):
        Uses scipy's argrelextrema to find ALL local extremes.
        More signals, ideal for sideways markets.

    For TREND_FOLLOWING (trend capture, swing trading):
        Uses zigzag algorithm to filter noise and only mark extremes
        with movement > threshold. Fewer signals, ideal for trending markets.
    """

    def __init__(
        self,
        strategy_type: StrategyType = StrategyType.RANGE_TRADING,
        window: int = 5,
        zigzag_threshold: float = 0.05,
        filter: bool = True
    ):
        """
        Initialize the extremes detector.

        Args:
            strategy_type: Type of trading strategy (determines algorithm)
            window: Number of candles on each side for argrelextrema (range trading)
            zigzag_threshold: Minimum % movement for zigzag (trend following), e.g., 0.05 = 5%
            filter: If True, ensures alternating max/min signals (removes consecutive same-type signals)
        """
        if window < 1:
            raise ValueError("Window must be >= 1")
        if zigzag_threshold <= 0:
            raise ValueError("Zigzag threshold must be > 0")

        self.strategy_type = strategy_type
        self.window = window
        self.zigzag_threshold = zigzag_threshold
        self.filter = filter

    def detect(
        self,
        df: pd.DataFrame,
        column: str = "close"
    ) -> pd.DataFrame:
        """
        Detect relative maxima and minima in the given data.

        Args:
            df: DataFrame with OHLCV data
            column: Column name to analyze (default: "close")

        Returns:
            DataFrame with added 'signal' column:
                1 = relative maximum
                -1 = relative minimum
                0 = no signal
        """
        if column not in df.columns:
            raise ValueError(f"Column '{column}' not found in DataFrame")

        if len(df) < self.window * 2 + 1:
            raise ValueError(
                f"DataFrame must have at least {self.window * 2 + 1} rows "
                f"for window size {self.window}"
            )

        if self.strategy_type == StrategyType.TREND_FOLLOWING:
            result = self._zigzag(df, column)
        else:
            result = self._argrelextrema(df, column)

        if self.filter:
            result = self._filter_alternating_signals(result, column)

        return result

    def _filter_alternating_signals(
        self,
        df: pd.DataFrame,
        column: str
    ) -> pd.DataFrame:
        """
        Filter signals to ensure strict alternation between maxima and minima.

        When consecutive signals of the same type are found:
        - For consecutive maxima: keep only the highest value
        - For consecutive minima: keep only the lowest value

        Args:
            df: DataFrame with 'signal' column
            column: Price column to compare values

        Returns:
            DataFrame with filtered signals
        """
        result = df.copy()
        signals = result["signal"].values.copy()
        values = result[column].values

        # Get indices of all signals (non-zero)
        signal_indices = np.where(signals != 0)[0]

        if len(signal_indices) < 2:
            return result

        # Build list of (index, signal_type, value)
        signal_list = [
            (idx, signals[idx], values[idx])
            for idx in signal_indices
        ]

        # Filter to ensure alternation
        filtered = []
        i = 0

        while i < len(signal_list):
            current_idx, current_type, current_value = signal_list[i]

            # Find all consecutive signals of the same type
            j = i + 1
            while j < len(signal_list) and signal_list[j][1] == current_type:
                j += 1

            # From i to j-1, all have the same signal type
            if j > i + 1:
                # Multiple consecutive signals of same type
                group = signal_list[i:j]
                if current_type == 1:
                    # Maxima: keep the one with highest value
                    best = max(group, key=lambda x: x[2])
                else:
                    # Minima: keep the one with lowest value
                    best = min(group, key=lambda x: x[2])
                filtered.append(best)
            else:
                # Single signal, keep it
                filtered.append(signal_list[i])

            i = j

        # Reset all signals to 0
        result["signal"] = 0

        # Set only the filtered signals
        for idx, signal_type, _ in filtered:
            result.iloc[idx, result.columns.get_loc("signal")] = signal_type

        return result

    def _argrelextrema(
        self,
        df: pd.DataFrame,
        column: str
    ) -> pd.DataFrame:
        """
        Detect extremes using scipy's argrelextrema.

        This method finds ALL local maxima and minima where the point
        is higher/lower than 'window' points on each side.
        Good for range trading and mean reversion strategies.

        Args:
            df: DataFrame with price data
            column: Column to analyze

        Returns:
            DataFrame with 'signal' column added
        """
        result = df.copy()
        values = result[column].values

        maxima_idx = argrelextrema(values, np.greater_equal, order=self.window)[0]
        minima_idx = argrelextrema(values, np.less_equal, order=self.window)[0]

        result["signal"] = 0
        result.iloc[maxima_idx, result.columns.get_loc("signal")] = 1
        result.iloc[minima_idx, result.columns.get_loc("signal")] = -1

        return result

    def _zigzag(
        self,
        df: pd.DataFrame,
        column: str
    ) -> pd.DataFrame:
        """
        Detect extremes using zigzag algorithm.

        This method only marks extremes where the price movement from
        the last extreme exceeds the threshold percentage.
        Good for trend following and swing trading strategies.

        Args:
            df: DataFrame with price data
            column: Column to analyze

        Returns:
            DataFrame with 'signal' column added
        """
        result = df.copy()
        result["signal"] = 0

        values = result[column].values
        n = len(values)

        if n < 2:
            return result

        pivots = []
        last_pivot_idx = 0
        last_pivot_value = values[0]
        last_pivot_type: Optional[int] = None

        for i in range(1, n):
            current_value = values[i]
            change_pct = (current_value - last_pivot_value) / last_pivot_value

            if last_pivot_type is None:
                if abs(change_pct) >= self.zigzag_threshold:
                    if change_pct > 0:
                        pivots.append((last_pivot_idx, -1))
                        last_pivot_type = 1
                    else:
                        pivots.append((last_pivot_idx, 1))
                        last_pivot_type = -1
                    last_pivot_idx = i
                    last_pivot_value = current_value

            elif last_pivot_type == 1:
                if current_value > last_pivot_value:
                    last_pivot_idx = i
                    last_pivot_value = current_value
                elif change_pct <= -self.zigzag_threshold:
                    pivots.append((last_pivot_idx, 1))
                    last_pivot_type = -1
                    last_pivot_idx = i
                    last_pivot_value = current_value

            else:
                if current_value < last_pivot_value:
                    last_pivot_idx = i
                    last_pivot_value = current_value
                elif change_pct >= self.zigzag_threshold:
                    pivots.append((last_pivot_idx, -1))
                    last_pivot_type = 1
                    last_pivot_idx = i
                    last_pivot_value = current_value

        if last_pivot_type is not None:
            pivots.append((last_pivot_idx, last_pivot_type))

        for idx, signal in pivots:
            result.iloc[idx, result.columns.get_loc("signal")] = signal

        return result

    def get_statistics(self, df: pd.DataFrame) -> dict:
        """
        Get statistics about the detected signals.

        Args:
            df: DataFrame with 'signal' column

        Returns:
            Dictionary with signal statistics
        """
        if "signal" not in df.columns:
            raise ValueError("DataFrame must have 'signal' column")

        signals = df["signal"]
        total = len(signals)
        maxima = (signals == 1).sum()
        minima = (signals == -1).sum()
        no_signal = (signals == 0).sum()

        return {
            "total_rows": total,
            "maxima_count": int(maxima),
            "minima_count": int(minima),
            "no_signal_count": int(no_signal),
            "maxima_pct": round(maxima / total * 100, 2) if total > 0 else 0,
            "minima_pct": round(minima / total * 100, 2) if total > 0 else 0,
            "signal_density": round((maxima + minima) / total * 100, 2) if total > 0 else 0
        }
