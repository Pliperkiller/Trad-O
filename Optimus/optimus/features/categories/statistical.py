"""
Indicadores estadísticos y de estructura de mercado.
"""

import pandas as pd
import numpy as np
from scipy import stats


def add_statistical_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Agrega indicadores estadísticos al DataFrame.

    Incluye:
    - Momentos estadísticos de retornos
    - Indicadores de régimen de mercado
    - Métricas de autocorrelación
    - Análisis de gaps

    Args:
        df: DataFrame con columnas OHLCV

    Returns:
        DataFrame con columnas estadísticas agregadas
    """
    close = df['close']
    high = df['high']
    low = df['low']
    open_price = df['open']
    volume = df['volume']

    returns = close.pct_change()

    # Skewness de retornos (asimetría)
    for period in [20, 50, 100]:
        df[f'return_skewness_{period}'] = returns.rolling(window=period).skew()

    # Kurtosis de retornos (colas pesadas)
    for period in [20, 50, 100]:
        df[f'return_kurtosis_{period}'] = returns.rolling(window=period).kurt()

    # Z-score del precio
    for period in [20, 50]:
        mean = close.rolling(window=period).mean()
        std = close.rolling(window=period).std()
        df[f'price_zscore_{period}'] = (close - mean) / std.replace(0, np.nan)

    # Autocorrelación de retornos
    for lag in [1, 5, 10]:
        df[f'return_autocorr_lag{lag}'] = returns.rolling(window=50).apply(
            lambda x: x.autocorr(lag=lag) if len(x) > lag else 0,
            raw=False
        ).fillna(0)

    # Hurst exponent (aproximación)
    df['hurst_exponent'] = _calculate_hurst_approx(close, 100)

    # Régimen de mercado
    sma_50 = close.rolling(window=50).mean()
    sma_200 = close.rolling(window=200).mean()

    # Clasificación de régimen (0-4)
    df['regime_trend'] = np.select(
        [
            (close > sma_200) & (sma_50 > sma_200),  # Bull strong
            (close > sma_200) & (sma_50 <= sma_200),  # Bull weak
            (close <= sma_200) & (sma_50 <= sma_200),  # Bear strong
            (close <= sma_200) & (sma_50 > sma_200),  # Bear weak
        ],
        [3, 2, 0, 1],
        default=2
    )

    # Volatilidad de régimen
    vol_20 = returns.rolling(window=20).std()
    vol_100 = returns.rolling(window=100).std()
    df['regime_volatility'] = np.select(
        [
            vol_20 < vol_100 * 0.75,  # Low volatility
            vol_20 > vol_100 * 1.25,  # High volatility
        ],
        [0, 2],
        default=1  # Normal
    )

    # Gap analysis
    gap = open_price - close.shift(1)
    gap_pct = (gap / close.shift(1)) * 100
    df['gap_pct'] = gap_pct.fillna(0)
    df['gap_filled'] = ((gap > 0) & (low <= close.shift(1))) | ((gap < 0) & (high >= close.shift(1)))

    # Consecutivos días arriba/abajo
    df['consecutive_up'] = _calculate_consecutive(returns > 0)
    df['consecutive_down'] = _calculate_consecutive(returns < 0)

    # Ratio de velas alcistas
    for period in [10, 20, 50]:
        bullish = (close > open_price).astype(int)
        df[f'bullish_ratio_{period}'] = bullish.rolling(window=period).mean() * 100

    # Candle body ratio
    body = (close - open_price).abs()
    total_range = high - low
    df['body_ratio'] = (body / total_range.replace(0, np.nan)).fillna(0.5)

    # Upper/Lower shadow ratio
    upper_shadow = high - pd.concat([close, open_price], axis=1).max(axis=1)
    lower_shadow = pd.concat([close, open_price], axis=1).min(axis=1) - low
    df['upper_shadow_ratio'] = (upper_shadow / total_range.replace(0, np.nan)).fillna(0)
    df['lower_shadow_ratio'] = (lower_shadow / total_range.replace(0, np.nan)).fillna(0)

    # Distancia al máximo/mínimo de N períodos
    for period in [20, 50, 100]:
        high_max = high.rolling(window=period).max()
        low_min = low.rolling(window=period).min()
        df[f'dist_from_high_{period}_pct'] = ((high_max - close) / close) * 100
        df[f'dist_from_low_{period}_pct'] = ((close - low_min) / close) * 100

    # Eficiencia del precio (distancia directa / distancia recorrida)
    for period in [10, 20]:
        direct_dist = (close - close.shift(period)).abs()
        path_dist = (close.diff().abs()).rolling(window=period).sum()
        df[f'price_efficiency_{period}'] = (direct_dist / path_dist.replace(0, np.nan)).fillna(0.5)

    # Volatilidad intrabar
    df['intrabar_volatility'] = ((high - low) / open_price) * 100

    # Momentum de volumen
    vol_ratio = volume / volume.rolling(window=20).mean()
    price_change = returns
    df['volume_momentum'] = vol_ratio * np.sign(price_change)

    return df


def _calculate_consecutive(condition: pd.Series) -> pd.Series:
    """Calcula días consecutivos que se cumple una condición."""
    result = pd.Series(index=condition.index, dtype=int)
    count = 0

    for i in range(len(condition)):
        if condition.iloc[i]:
            count += 1
        else:
            count = 0
        result.iloc[i] = count

    return result


def _calculate_hurst_approx(
    series: pd.Series,
    max_lag: int = 100
) -> pd.Series:
    """
    Calcula aproximación del exponente de Hurst usando R/S analysis.

    H > 0.5: Serie trending
    H = 0.5: Random walk
    H < 0.5: Mean reverting
    """
    def hurst(x):
        if len(x) < 20:
            return 0.5

        lags = range(2, min(len(x) // 2, 20))
        tau = []
        rs_values = []

        for lag in lags:
            # Dividir en subseries
            n_chunks = len(x) // lag
            if n_chunks < 2:
                continue

            rs_list = []
            for i in range(n_chunks):
                chunk = x[i * lag:(i + 1) * lag]
                mean_chunk = chunk.mean()
                cumdev = np.cumsum(chunk - mean_chunk)
                r = cumdev.max() - cumdev.min()
                s = chunk.std()
                if s > 0:
                    rs_list.append(r / s)

            if rs_list:
                tau.append(lag)
                rs_values.append(np.mean(rs_list))

        if len(tau) < 3:
            return 0.5

        # Regresión log-log
        log_tau = np.log(tau)
        log_rs = np.log(rs_values)

        try:
            slope, _, _, _, _ = stats.linregress(log_tau, log_rs)
            return np.clip(slope, 0, 1)
        except:
            return 0.5

    return series.rolling(window=max_lag).apply(hurst, raw=True).fillna(0.5)
