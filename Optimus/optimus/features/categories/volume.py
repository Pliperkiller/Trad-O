"""
Indicadores de volumen.
"""

import pandas as pd
import numpy as np


def add_volume_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Agrega indicadores de volumen al DataFrame.

    Todos los indicadores están normalizados para ser escala-invariantes:
    - Ratios respecto a promedios
    - Porcentajes
    - Indicadores 0-100 o -100 a 100

    Args:
        df: DataFrame con columnas OHLCV

    Returns:
        DataFrame con columnas de volumen agregadas
    """
    close = df['close']
    high = df['high']
    low = df['low']
    volume = df['volume']

    # Volume ratio vs SMA (escala-invariante)
    for period in [10, 20, 50]:
        vol_sma = volume.rolling(window=period).mean()
        df[f'volume_ratio_{period}'] = volume / vol_sma.replace(0, np.nan)

    # Volume change (porcentaje)
    df['volume_change_pct'] = volume.pct_change() * 100

    # OBV normalizado (variación porcentual)
    obv = _calculate_obv(close, volume)
    obv_sma = obv.rolling(window=20).mean()
    df['obv_ratio'] = obv / obv_sma.replace(0, np.nan)
    df['obv_change_pct'] = obv.pct_change(20) * 100

    # MFI (Money Flow Index) - ya es 0-100
    for period in [14, 21]:
        df[f'mfi_{period}'] = _calculate_mfi(high, low, close, volume, period)

    # CMF (Chaikin Money Flow) - ya es -1 a 1, multiplicamos por 100
    for period in [20, 21]:
        df[f'cmf_{period}'] = _calculate_cmf(high, low, close, volume, period) * 100

    # ADL (Accumulation/Distribution Line) normalizada
    adl = _calculate_adl(high, low, close, volume)
    adl_sma = adl.rolling(window=20).mean()
    df['adl_ratio'] = adl / adl_sma.replace(0, np.nan)

    # VWAP deviation (porcentaje)
    vwap = _calculate_vwap(high, low, close, volume)
    df['vwap_dev_pct'] = ((close - vwap) / vwap) * 100

    # Volume Price Trend normalizado
    vpt = _calculate_vpt(close, volume)
    vpt_sma = vpt.rolling(window=20).mean()
    df['vpt_ratio'] = vpt / vpt_sma.replace(0, np.nan)

    # Ease of Movement
    df['eom_14'] = _calculate_eom(high, low, volume, 14)

    # Force Index normalizado
    fi = _calculate_force_index(close, volume, 13)
    fi_std = fi.rolling(window=50).std()
    df['force_index_norm'] = fi / fi_std.replace(0, np.nan)

    # Volume-weighted close position in range (0-100)
    df['vol_weighted_pos'] = _calculate_vol_weighted_position(high, low, close, volume)

    return df


def _calculate_obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    """Calcula On-Balance Volume."""
    direction = np.sign(close.diff())
    obv = (direction * volume).cumsum()
    return obv


def _calculate_mfi(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    volume: pd.Series,
    period: int = 14
) -> pd.Series:
    """Calcula Money Flow Index (0-100)."""
    tp = (high + low + close) / 3
    mf = tp * volume

    tp_diff = tp.diff()
    pos_mf = np.where(tp_diff > 0, mf, 0)
    neg_mf = np.where(tp_diff < 0, mf, 0)

    pos_mf = pd.Series(pos_mf, index=close.index)
    neg_mf = pd.Series(neg_mf, index=close.index)

    pos_sum = pos_mf.rolling(window=period).sum()
    neg_sum = neg_mf.rolling(window=period).sum()

    mfr = pos_sum / neg_sum.replace(0, np.nan)
    mfi = 100 - (100 / (1 + mfr))

    return mfi.fillna(50)


def _calculate_cmf(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    volume: pd.Series,
    period: int = 20
) -> pd.Series:
    """Calcula Chaikin Money Flow (-1 a 1)."""
    clv = ((close - low) - (high - close)) / (high - low).replace(0, np.nan)
    clv = clv.fillna(0)

    mfv = clv * volume

    cmf = mfv.rolling(window=period).sum() / volume.rolling(window=period).sum()

    return cmf.fillna(0)


def _calculate_adl(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    volume: pd.Series
) -> pd.Series:
    """Calcula Accumulation/Distribution Line."""
    clv = ((close - low) - (high - close)) / (high - low).replace(0, np.nan)
    clv = clv.fillna(0)

    adl = (clv * volume).cumsum()

    return adl


def _calculate_vwap(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    volume: pd.Series,
    period: int = 20
) -> pd.Series:
    """Calcula VWAP rolling."""
    tp = (high + low + close) / 3
    vwap = (tp * volume).rolling(window=period).sum() / volume.rolling(window=period).sum()

    return vwap


def _calculate_vpt(close: pd.Series, volume: pd.Series) -> pd.Series:
    """Calcula Volume Price Trend."""
    pct_change = close.pct_change()
    vpt = (pct_change * volume).cumsum()

    return vpt


def _calculate_eom(
    high: pd.Series,
    low: pd.Series,
    volume: pd.Series,
    period: int = 14
) -> pd.Series:
    """Calcula Ease of Movement."""
    dm = ((high + low) / 2) - ((high.shift(1) + low.shift(1)) / 2)
    br = volume / (high - low).replace(0, np.nan)

    eom = dm / br.replace(0, np.nan)
    eom_sma = eom.rolling(window=period).mean()

    # Normalizar dividiendo por std
    eom_std = eom_sma.rolling(window=50).std()
    eom_norm = eom_sma / eom_std.replace(0, np.nan)

    return eom_norm.fillna(0)


def _calculate_force_index(
    close: pd.Series,
    volume: pd.Series,
    period: int = 13
) -> pd.Series:
    """Calcula Force Index."""
    fi = close.diff() * volume
    fi_ema = fi.ewm(span=period, adjust=False).mean()

    return fi_ema


def _calculate_vol_weighted_position(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    volume: pd.Series,
    period: int = 20
) -> pd.Series:
    """Calcula posición del precio ponderada por volumen (0-100)."""
    price_range = high.rolling(window=period).max() - low.rolling(window=period).min()
    position = (close - low.rolling(window=period).min()) / price_range.replace(0, np.nan)

    # Ponderar por volumen relativo
    vol_weight = volume / volume.rolling(window=period).mean()
    weighted_pos = position * vol_weight.clip(0.5, 2)

    # Normalizar a 0-100
    weighted_pos = weighted_pos.clip(0, 1) * 100

    return weighted_pos.fillna(50)
