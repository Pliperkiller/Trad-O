"""
Indicadores de volatilidad.
"""

import pandas as pd
import numpy as np


def add_volatility_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Agrega indicadores de volatilidad al DataFrame.

    Todos los indicadores están normalizados para ser escala-invariantes:
    - ATR como porcentaje del precio
    - Ancho de bandas como porcentaje
    - Posición dentro de bandas como 0-100

    Args:
        df: DataFrame con columnas OHLCV

    Returns:
        DataFrame con columnas de volatilidad agregadas
    """
    close = df['close']
    high = df['high']
    low = df['low']

    # ATR como porcentaje del precio
    for period in [7, 14, 21]:
        atr = _calculate_atr(high, low, close, period)
        df[f'atr_{period}_pct'] = (atr / close) * 100

    # Volatilidad histórica (desviación estándar de retornos)
    returns = close.pct_change()
    for period in [10, 20, 50]:
        df[f'volatility_{period}'] = returns.rolling(window=period).std() * np.sqrt(252) * 100

    # Volatilidad ratio (corto/largo plazo)
    vol_short = returns.rolling(window=10).std()
    vol_long = returns.rolling(window=50).std()
    df['volatility_ratio'] = vol_short / vol_long.replace(0, np.nan)

    # Bollinger Bands
    for period in [20]:
        sma, upper, lower = _calculate_bollinger(close, period)
        df[f'bb_width_{period}_pct'] = ((upper - lower) / sma) * 100
        df[f'bb_position_{period}'] = ((close - lower) / (upper - lower).replace(0, np.nan)) * 100
        df[f'bb_upper_dev_{period}_pct'] = ((upper - close) / close) * 100
        df[f'bb_lower_dev_{period}_pct'] = ((close - lower) / close) * 100

    # Keltner Channels
    kc_mid, kc_upper, kc_lower = _calculate_keltner(high, low, close, 20, 2.0)
    df['kc_width_pct'] = ((kc_upper - kc_lower) / kc_mid) * 100
    df['kc_position'] = ((close - kc_lower) / (kc_upper - kc_lower).replace(0, np.nan)) * 100

    # Donchian Channels
    for period in [20, 55]:
        dc_upper, dc_lower = _calculate_donchian(high, low, period)
        df[f'dc_width_{period}_pct'] = ((dc_upper - dc_lower) / close) * 100
        df[f'dc_position_{period}'] = ((close - dc_lower) / (dc_upper - dc_lower).replace(0, np.nan)) * 100

    # True Range como porcentaje
    tr = _calculate_true_range(high, low, close)
    df['tr_pct'] = (tr / close) * 100

    # Rango diario como porcentaje
    df['daily_range_pct'] = ((high - low) / close) * 100

    # Normalized ATR (NATR)
    atr_14 = _calculate_atr(high, low, close, 14)
    df['natr_14'] = (atr_14 / close) * 100

    # Ulcer Index
    df['ulcer_index_14'] = _calculate_ulcer_index(close, 14)

    # Choppiness Index (0-100)
    df['choppiness_14'] = _calculate_choppiness(high, low, close, 14)

    # Historical Volatility vs Implied (aproximación usando ATR)
    df['atr_expansion'] = atr_14 / atr_14.rolling(window=100).mean()

    # Standard deviation del rango
    df['range_std'] = ((high - low) / close).rolling(window=20).std() * 100

    # Squeeze indicator (BB inside KC)
    bb_upper = close.rolling(window=20).mean() + 2 * close.rolling(window=20).std()
    bb_lower = close.rolling(window=20).mean() - 2 * close.rolling(window=20).std()
    df['squeeze_on'] = ((bb_lower > kc_lower) & (bb_upper < kc_upper)).astype(int)

    return df


def _calculate_atr(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14
) -> pd.Series:
    """Calcula Average True Range."""
    tr = _calculate_true_range(high, low, close)
    atr = tr.ewm(alpha=1/period, min_periods=period).mean()
    return atr


def _calculate_true_range(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series
) -> pd.Series:
    """Calcula True Range."""
    prev_close = close.shift(1)
    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()

    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr


def _calculate_bollinger(
    close: pd.Series,
    period: int = 20,
    std_dev: float = 2.0
) -> tuple:
    """Calcula Bollinger Bands."""
    sma = close.rolling(window=period).mean()
    std = close.rolling(window=period).std()

    upper = sma + (std_dev * std)
    lower = sma - (std_dev * std)

    return sma, upper, lower


def _calculate_keltner(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 20,
    multiplier: float = 2.0
) -> tuple:
    """Calcula Keltner Channels."""
    ema = close.ewm(span=period, adjust=False).mean()
    atr = _calculate_atr(high, low, close, period)

    upper = ema + (multiplier * atr)
    lower = ema - (multiplier * atr)

    return ema, upper, lower


def _calculate_donchian(
    high: pd.Series,
    low: pd.Series,
    period: int = 20
) -> tuple:
    """Calcula Donchian Channels."""
    upper = high.rolling(window=period).max()
    lower = low.rolling(window=period).min()

    return upper, lower


def _calculate_ulcer_index(close: pd.Series, period: int = 14) -> pd.Series:
    """Calcula Ulcer Index."""
    rolling_max = close.rolling(window=period).max()
    drawdown = ((close - rolling_max) / rolling_max) * 100
    squared_dd = drawdown ** 2
    ulcer = np.sqrt(squared_dd.rolling(window=period).mean())

    return ulcer.fillna(0)


def _calculate_choppiness(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14
) -> pd.Series:
    """Calcula Choppiness Index (0-100)."""
    tr = _calculate_true_range(high, low, close)
    atr_sum = tr.rolling(window=period).sum()

    high_max = high.rolling(window=period).max()
    low_min = low.rolling(window=period).min()

    chop = 100 * np.log10(atr_sum / (high_max - low_min).replace(0, np.nan)) / np.log10(period)

    return chop.fillna(50)
