"""
Indicadores de tendencia.
"""

import pandas as pd
import numpy as np


def add_trend_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Agrega indicadores de tendencia al DataFrame.

    Todos los indicadores están normalizados para ser escala-invariantes:
    - Desviación de medias como porcentaje
    - Pendientes como porcentaje de cambio
    - Posiciones relativas 0-100

    Args:
        df: DataFrame con columnas OHLCV

    Returns:
        DataFrame con columnas de tendencia agregadas
    """
    close = df['close']
    high = df['high']
    low = df['low']

    # EMAs - desviación del precio como porcentaje
    for period in [9, 21, 50, 100, 200]:
        ema = close.ewm(span=period, adjust=False).mean()
        df[f'ema_{period}_dev_pct'] = ((close - ema) / ema) * 100

    # SMAs - desviación del precio como porcentaje
    for period in [20, 50, 100, 200]:
        sma = close.rolling(window=period).mean()
        df[f'sma_{period}_dev_pct'] = ((close - sma) / sma) * 100

    # Pendiente de EMAs (porcentaje de cambio)
    for period in [21, 50, 200]:
        ema = close.ewm(span=period, adjust=False).mean()
        df[f'ema_{period}_slope_pct'] = ema.pct_change(5) * 100

    # Cruces de medias (distancia normalizada)
    ema_9 = close.ewm(span=9, adjust=False).mean()
    ema_21 = close.ewm(span=21, adjust=False).mean()
    ema_50 = close.ewm(span=50, adjust=False).mean()
    ema_200 = close.ewm(span=200, adjust=False).mean()

    df['ema_9_21_diff_pct'] = ((ema_9 - ema_21) / ema_21) * 100
    df['ema_21_50_diff_pct'] = ((ema_21 - ema_50) / ema_50) * 100
    df['ema_50_200_diff_pct'] = ((ema_50 - ema_200) / ema_200) * 100

    # Ichimoku normalizado
    tenkan, kijun, senkou_a, senkou_b, chikou = _calculate_ichimoku(high, low, close)
    df['ichimoku_tk_diff_pct'] = ((tenkan - kijun) / kijun) * 100
    df['ichimoku_price_vs_cloud_pct'] = ((close - senkou_a) / senkou_a) * 100
    df['ichimoku_cloud_thickness_pct'] = ((senkou_a - senkou_b) / close) * 100

    # Supertrend (posición relativa al precio)
    supertrend, direction = _calculate_supertrend(high, low, close)
    df['supertrend_dev_pct'] = ((close - supertrend) / supertrend) * 100
    df['supertrend_direction'] = direction  # 1 = bullish, -1 = bearish

    # Parabolic SAR (distancia normalizada)
    psar = _calculate_parabolic_sar(high, low, close)
    df['psar_dev_pct'] = ((close - psar) / psar) * 100

    # Aroon (ya es 0-100)
    aroon_up, aroon_down = _calculate_aroon(high, low, 25)
    df['aroon_up_25'] = aroon_up
    df['aroon_down_25'] = aroon_down
    df['aroon_oscillator'] = aroon_up - aroon_down  # -100 a 100

    # TRIX (ya es porcentaje)
    df['trix_14'] = _calculate_trix(close, 14)

    # DPO (Detrended Price Oscillator) normalizado
    df['dpo_20_pct'] = _calculate_dpo(close, 20)

    # Vortex Indicator
    vi_plus, vi_minus = _calculate_vortex(high, low, close, 14)
    df['vortex_plus_14'] = vi_plus
    df['vortex_minus_14'] = vi_minus
    df['vortex_diff'] = vi_plus - vi_minus

    # Mass Index
    df['mass_index_25'] = _calculate_mass_index(high, low, 9, 25)

    # Linear regression slope normalizado
    for period in [14, 50]:
        df[f'lr_slope_{period}_pct'] = _calculate_lr_slope(close, period)

    # Posición en rango de largo plazo (0-100)
    for period in [50, 100, 200]:
        high_max = high.rolling(window=period).max()
        low_min = low.rolling(window=period).min()
        df[f'position_in_range_{period}'] = ((close - low_min) / (high_max - low_min).replace(0, np.nan)) * 100

    return df


def _calculate_ichimoku(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series
) -> tuple:
    """Calcula componentes de Ichimoku."""
    # Tenkan-sen (línea de conversión) - 9 períodos
    high_9 = high.rolling(window=9).max()
    low_9 = low.rolling(window=9).min()
    tenkan = (high_9 + low_9) / 2

    # Kijun-sen (línea base) - 26 períodos
    high_26 = high.rolling(window=26).max()
    low_26 = low.rolling(window=26).min()
    kijun = (high_26 + low_26) / 2

    # Senkou Span A - promedio de tenkan y kijun, desplazado 26 períodos
    senkou_a = ((tenkan + kijun) / 2).shift(26)

    # Senkou Span B - 52 períodos, desplazado 26 períodos
    high_52 = high.rolling(window=52).max()
    low_52 = low.rolling(window=52).min()
    senkou_b = ((high_52 + low_52) / 2).shift(26)

    # Chikou Span - precio de cierre desplazado 26 períodos hacia atrás
    chikou = close.shift(-26)

    return tenkan, kijun, senkou_a, senkou_b, chikou


def _calculate_supertrend(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 10,
    multiplier: float = 3.0
) -> tuple:
    """Calcula Supertrend."""
    # ATR
    tr = pd.concat([
        high - low,
        (high - close.shift(1)).abs(),
        (low - close.shift(1)).abs()
    ], axis=1).max(axis=1)
    atr = tr.rolling(window=period).mean()

    # Bandas básicas
    hl2 = (high + low) / 2
    upper_band = hl2 + (multiplier * atr)
    lower_band = hl2 - (multiplier * atr)

    # Calcular Supertrend
    supertrend = pd.Series(index=close.index, dtype=float)
    direction = pd.Series(index=close.index, dtype=float)

    supertrend.iloc[0] = upper_band.iloc[0]
    direction.iloc[0] = 1

    for i in range(1, len(close)):
        if close.iloc[i] > supertrend.iloc[i-1]:
            supertrend.iloc[i] = max(lower_band.iloc[i], supertrend.iloc[i-1]) if direction.iloc[i-1] == 1 else lower_band.iloc[i]
            direction.iloc[i] = 1
        else:
            supertrend.iloc[i] = min(upper_band.iloc[i], supertrend.iloc[i-1]) if direction.iloc[i-1] == -1 else upper_band.iloc[i]
            direction.iloc[i] = -1

    return supertrend, direction


def _calculate_parabolic_sar(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    af_start: float = 0.02,
    af_max: float = 0.2
) -> pd.Series:
    """Calcula Parabolic SAR."""
    psar = close.copy()
    psar.iloc[0] = low.iloc[0]

    bull = True
    af = af_start
    ep = high.iloc[0]

    for i in range(1, len(close)):
        if bull:
            psar.iloc[i] = psar.iloc[i-1] + af * (ep - psar.iloc[i-1])
            psar.iloc[i] = min(psar.iloc[i], low.iloc[i-1], low.iloc[i-2] if i > 1 else low.iloc[i-1])

            if low.iloc[i] < psar.iloc[i]:
                bull = False
                psar.iloc[i] = ep
                af = af_start
                ep = low.iloc[i]
            else:
                if high.iloc[i] > ep:
                    ep = high.iloc[i]
                    af = min(af + af_start, af_max)
        else:
            psar.iloc[i] = psar.iloc[i-1] + af * (ep - psar.iloc[i-1])
            psar.iloc[i] = max(psar.iloc[i], high.iloc[i-1], high.iloc[i-2] if i > 1 else high.iloc[i-1])

            if high.iloc[i] > psar.iloc[i]:
                bull = True
                psar.iloc[i] = ep
                af = af_start
                ep = high.iloc[i]
            else:
                if low.iloc[i] < ep:
                    ep = low.iloc[i]
                    af = min(af + af_start, af_max)

    return psar


def _calculate_aroon(high: pd.Series, low: pd.Series, period: int = 25) -> tuple:
    """Calcula Aroon Up y Down (0-100)."""
    aroon_up = high.rolling(window=period + 1).apply(
        lambda x: ((period - (period - x.argmax())) / period) * 100,
        raw=True
    )
    aroon_down = low.rolling(window=period + 1).apply(
        lambda x: ((period - (period - x.argmin())) / period) * 100,
        raw=True
    )

    return aroon_up.fillna(50), aroon_down.fillna(50)


def _calculate_trix(close: pd.Series, period: int = 14) -> pd.Series:
    """Calcula TRIX (porcentaje)."""
    ema1 = close.ewm(span=period, adjust=False).mean()
    ema2 = ema1.ewm(span=period, adjust=False).mean()
    ema3 = ema2.ewm(span=period, adjust=False).mean()

    trix = ema3.pct_change() * 100

    return trix.fillna(0)


def _calculate_dpo(close: pd.Series, period: int = 20) -> pd.Series:
    """Calcula DPO normalizado (porcentaje)."""
    shift_period = period // 2 + 1
    sma = close.rolling(window=period).mean()

    dpo = close.shift(shift_period) - sma
    dpo_pct = (dpo / sma) * 100

    return dpo_pct.fillna(0)


def _calculate_vortex(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14
) -> tuple:
    """Calcula Vortex Indicator."""
    tr = pd.concat([
        high - low,
        (high - close.shift(1)).abs(),
        (low - close.shift(1)).abs()
    ], axis=1).max(axis=1)

    vm_plus = (high - low.shift(1)).abs()
    vm_minus = (low - high.shift(1)).abs()

    tr_sum = tr.rolling(window=period).sum()
    vi_plus = vm_plus.rolling(window=period).sum() / tr_sum.replace(0, np.nan)
    vi_minus = vm_minus.rolling(window=period).sum() / tr_sum.replace(0, np.nan)

    return vi_plus.fillna(1), vi_minus.fillna(1)


def _calculate_mass_index(
    high: pd.Series,
    low: pd.Series,
    ema_period: int = 9,
    sum_period: int = 25
) -> pd.Series:
    """Calcula Mass Index."""
    hl_range = high - low
    ema1 = hl_range.ewm(span=ema_period, adjust=False).mean()
    ema2 = ema1.ewm(span=ema_period, adjust=False).mean()

    ratio = ema1 / ema2.replace(0, np.nan)
    mass_index = ratio.rolling(window=sum_period).sum()

    return mass_index.fillna(25)


def _calculate_lr_slope(close: pd.Series, period: int) -> pd.Series:
    """Calcula pendiente de regresión lineal normalizada."""
    def calc_slope(x):
        if len(x) < period:
            return 0
        y = np.arange(len(x))
        slope = np.polyfit(y, x, 1)[0]
        # Normalizar como porcentaje por período
        return (slope / x.mean()) * 100

    return close.rolling(window=period).apply(calc_slope, raw=True).fillna(0)
