"""
Indicadores de momentum.
"""

import pandas as pd
import numpy as np


def add_momentum_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Agrega indicadores de momentum al DataFrame.

    Todos los indicadores están normalizados para ser escala-invariantes:
    - RSI: 0-100
    - Stochastic: 0-100
    - Williams %R: -100 a 0
    - Otros: porcentajes o ratios

    Args:
        df: DataFrame con columnas OHLCV

    Returns:
        DataFrame con columnas de momentum agregadas
    """
    close = df['close']
    high = df['high']
    low = df['low']

    # RSI múltiples períodos
    for period in [7, 14, 21]:
        df[f'rsi_{period}'] = _calculate_rsi(close, period)

    # Stochastic Oscillator
    for k_period in [14, 21]:
        stoch_k, stoch_d = _calculate_stochastic(high, low, close, k_period)
        df[f'stoch_k_{k_period}'] = stoch_k
        df[f'stoch_d_{k_period}'] = stoch_d

    # Williams %R
    for period in [14, 21]:
        df[f'williams_r_{period}'] = _calculate_williams_r(high, low, close, period)

    # ROC (Rate of Change) - ya es porcentaje
    for period in [5, 10, 20]:
        df[f'roc_{period}'] = (close / close.shift(period) - 1) * 100

    # Momentum como porcentaje
    for period in [10, 20]:
        df[f'momentum_{period}_pct'] = (close - close.shift(period)) / close.shift(period) * 100

    # CCI (Commodity Channel Index)
    for period in [14, 20]:
        df[f'cci_{period}'] = _calculate_cci(high, low, close, period)

    # MACD normalizado
    macd, signal, hist = _calculate_macd(close)
    df['macd_pct'] = (macd / close) * 100  # Normalizado como % del precio
    df['macd_signal_pct'] = (signal / close) * 100
    df['macd_hist_pct'] = (hist / close) * 100

    # ADX (ya es 0-100)
    df['adx_14'] = _calculate_adx(high, low, close, 14)

    # +DI y -DI (0-100)
    plus_di, minus_di = _calculate_directional_indicators(high, low, close, 14)
    df['plus_di_14'] = plus_di
    df['minus_di_14'] = minus_di
    df['di_diff'] = plus_di - minus_di  # Diferencia normalizada

    return df


def _calculate_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Calcula RSI (0-100)."""
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = (-delta).where(delta < 0, 0.0)

    avg_gain = gain.ewm(alpha=1/period, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1/period, min_periods=period).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))

    return rsi.fillna(50)


def _calculate_stochastic(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    k_period: int = 14,
    d_period: int = 3
) -> tuple:
    """Calcula Stochastic K y D (0-100)."""
    lowest_low = low.rolling(window=k_period).min()
    highest_high = high.rolling(window=k_period).max()

    stoch_k = ((close - lowest_low) / (highest_high - lowest_low).replace(0, np.nan)) * 100
    stoch_d = stoch_k.rolling(window=d_period).mean()

    return stoch_k.fillna(50), stoch_d.fillna(50)


def _calculate_williams_r(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14
) -> pd.Series:
    """Calcula Williams %R (-100 a 0)."""
    highest_high = high.rolling(window=period).max()
    lowest_low = low.rolling(window=period).min()

    wr = ((highest_high - close) / (highest_high - lowest_low).replace(0, np.nan)) * -100

    return wr.fillna(-50)


def _calculate_cci(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 20
) -> pd.Series:
    """Calcula CCI (típicamente -200 a +200)."""
    tp = (high + low + close) / 3
    sma_tp = tp.rolling(window=period).mean()
    mad = tp.rolling(window=period).apply(lambda x: np.abs(x - x.mean()).mean())

    cci = (tp - sma_tp) / (0.015 * mad.replace(0, np.nan))

    return cci.fillna(0)


def _calculate_macd(
    close: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9
) -> tuple:
    """Calcula MACD, Signal y Histogram."""
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()

    macd = ema_fast - ema_slow
    signal_line = macd.ewm(span=signal, adjust=False).mean()
    histogram = macd - signal_line

    return macd, signal_line, histogram


def _calculate_adx(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14
) -> pd.Series:
    """Calcula ADX (0-100)."""
    plus_di, minus_di = _calculate_directional_indicators(high, low, close, period)

    dx = (np.abs(plus_di - minus_di) / (plus_di + minus_di).replace(0, np.nan)) * 100
    adx = dx.ewm(alpha=1/period, min_periods=period).mean()

    return adx.fillna(25)


def _calculate_directional_indicators(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14
) -> tuple:
    """Calcula +DI y -DI (0-100)."""
    tr = _calculate_true_range(high, low, close)

    up_move = high.diff()
    down_move = -low.diff()

    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0)

    plus_dm = pd.Series(plus_dm, index=high.index)
    minus_dm = pd.Series(minus_dm, index=high.index)

    atr = tr.ewm(alpha=1/period, min_periods=period).mean()
    plus_di = 100 * (plus_dm.ewm(alpha=1/period, min_periods=period).mean() / atr.replace(0, np.nan))
    minus_di = 100 * (minus_dm.ewm(alpha=1/period, min_periods=period).mean() / atr.replace(0, np.nan))

    return plus_di.fillna(25), minus_di.fillna(25)


def _calculate_true_range(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series
) -> pd.Series:
    """Calcula True Range."""
    prev_close = close.shift(1)
    tr1 = high - low
    tr2 = np.abs(high - prev_close)
    tr3 = np.abs(low - prev_close)

    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr
