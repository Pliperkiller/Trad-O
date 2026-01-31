"""
Calculadora principal de features - Versión optimizada.
"""

import pandas as pd
import numpy as np
from typing import List, Optional, Dict
import warnings


def add_all_features(
    df: pd.DataFrame,
    categories: Optional[List[str]] = None,
    inplace: bool = False,
    include_slow: bool = False
) -> pd.DataFrame:
    """
    Agrega todos los indicadores técnicos al DataFrame.

    Calcula ~100 indicadores organizados en categorías:
    - momentum: RSI, Stochastic, MACD, ADX, etc.
    - volume: OBV, MFI, CMF, VWAP, etc.
    - trend: EMAs, SMAs, Ichimoku, Supertrend, etc.
    - volatility: ATR, Bollinger, Keltner, etc.
    - statistical: Skewness, Kurtosis, régimen, etc.

    Todos los indicadores están normalizados para ser escala-invariantes.

    Args:
        df: DataFrame con columnas OHLCV (open, high, low, close, volume)
        categories: Lista de categorías a calcular. None = todas.
        inplace: Si True, modifica el DataFrame original
        include_slow: Si True, incluye indicadores lentos (Hurst, autocorr)

    Returns:
        DataFrame con columnas de indicadores agregadas
    """
    if not inplace:
        df = df.copy()

    # Validar columnas requeridas
    required = {'open', 'high', 'low', 'close', 'volume'}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Columnas faltantes: {missing}")

    # Categorías disponibles
    if categories is None:
        categories = ['momentum', 'volume', 'trend', 'volatility', 'statistical']

    # Validar categorías
    valid_categories = {'momentum', 'volume', 'trend', 'volatility', 'statistical'}
    invalid = set(categories) - valid_categories
    if invalid:
        raise ValueError(f"Categorías no válidas: {invalid}")

    # Extraer series para evitar accesos repetidos
    close = df['close'].values
    high = df['high'].values
    low = df['low'].values
    open_price = df['open'].values
    volume = df['volume'].values
    index = df.index

    # Diccionario para acumular todas las features
    features: Dict[str, np.ndarray] = {}

    # Calcular features por categoría
    if 'momentum' in categories:
        features.update(_calc_momentum_features(close, high, low))

    if 'volume' in categories:
        features.update(_calc_volume_features(close, high, low, volume))

    if 'trend' in categories:
        features.update(_calc_trend_features(close, high, low))

    if 'volatility' in categories:
        features.update(_calc_volatility_features(close, high, low))

    if 'statistical' in categories:
        features.update(_calc_statistical_features(
            close, high, low, open_price, volume, include_slow
        ))

    # Time features (si el índice es datetime)
    if isinstance(index, pd.DatetimeIndex):
        features.update(_calc_time_features(index))

    # Agregar todas las features de una vez (evita fragmentación)
    df_features = pd.DataFrame(features, index=index)
    result = pd.concat([df, df_features], axis=1)

    return result


def _calc_time_features(index: pd.DatetimeIndex) -> Dict[str, np.ndarray]:
    """Calcula features de tiempo cíclicas."""
    features = {}

    hour = index.hour.values
    dow = index.dayofweek.values

    # Features cíclicas para hora (0-23)
    features['hour_sin'] = np.sin(2 * np.pi * hour / 24)
    features['hour_cos'] = np.cos(2 * np.pi * hour / 24)

    # Features cíclicas para día de la semana (0-6)
    features['dow_sin'] = np.sin(2 * np.pi * dow / 7)
    features['dow_cos'] = np.cos(2 * np.pi * dow / 7)

    return features


def _calc_momentum_features(close: np.ndarray, high: np.ndarray, low: np.ndarray) -> Dict[str, np.ndarray]:
    """Calcula indicadores de momentum."""
    features = {}

    # RSI múltiples períodos
    rsi_14 = _rsi(close, 14)
    rsi_7 = _rsi(close, 7)
    features['rsi_7'] = rsi_7
    features['rsi_14'] = rsi_14
    features['rsi_21'] = _rsi(close, 21)
    features['rsi_smooth'] = _sma(rsi_14, 3)

    # Stochastic RSI
    rsi_min = _rolling_min(rsi_14, 14)
    rsi_max = _rolling_max(rsi_14, 14)
    with np.errstate(divide='ignore', invalid='ignore'):
        rsi_range = rsi_max - rsi_min
        stoch_rsi = np.where(rsi_range != 0, (rsi_14 - rsi_min) / rsi_range, 0.5)
    features['stoch_rsi'] = stoch_rsi
    features['stoch_rsi_k'] = _sma(stoch_rsi, 3)
    features['stoch_rsi_d'] = _sma(features['stoch_rsi_k'], 3)

    # Stochastic clásico
    for k_period in [14, 21]:
        stoch_k, stoch_d = _stochastic(high, low, close, k_period)
        features[f'stoch_k_{k_period}'] = stoch_k
        features[f'stoch_d_{k_period}'] = stoch_d

    # Williams %R
    for period in [14, 21]:
        features[f'williams_r_{period}'] = _williams_r(high, low, close, period)

    # ROC (Rate of Change)
    for period in [5, 10, 20]:
        features[f'roc_{period}'] = _roc(close, period)

    # Momentum como porcentaje
    for period in [10, 20]:
        features[f'momentum_{period}_pct'] = _momentum_pct(close, period)

    # CCI
    for period in [14, 20]:
        features[f'cci_{period}'] = _cci(high, low, close, period)
    # CCI normalizado a 0-100
    features['cci_20_norm'] = (features['cci_20'] + 500) / 10

    # Ultimate Oscillator
    features['ultimate_osc'] = _ultimate_oscillator(high, low, close)

    # KST - Know Sure Thing
    kst, kst_signal = _kst(close)
    features['kst'] = np.clip(kst, -50, 50)
    features['kst_signal'] = np.clip(kst_signal, -50, 50)
    features['kst_hist'] = np.clip(kst - kst_signal, -20, 20)

    # MACD normalizado
    macd, signal, hist = _macd(close)
    with np.errstate(divide='ignore', invalid='ignore'):
        features['macd_pct'] = np.where(close != 0, (macd / close) * 100, 0)
        features['macd_signal_pct'] = np.where(close != 0, (signal / close) * 100, 0)
        features['macd_hist_pct'] = np.where(close != 0, (hist / close) * 100, 0)

    # ADX
    features['adx_14'] = _adx(high, low, close, 14)

    # +DI y -DI
    plus_di, minus_di = _directional_indicators(high, low, close, 14)
    features['plus_di_14'] = plus_di
    features['minus_di_14'] = minus_di
    features['di_diff'] = plus_di - minus_di

    # Price slopes y acceleration
    for period in [3, 5]:
        features[f'price_slope_{period}_pct'] = _pct_change(close, period) * 100
    features['price_acceleration'] = features['price_slope_3_pct'] - np.roll(features['price_slope_3_pct'], 3)
    features['price_acceleration'][:3] = 0

    # RSI divergence
    price_max_10 = _rolling_max(close, 10)
    rsi_max_10 = _rolling_max(rsi_7, 10)
    with np.errstate(divide='ignore', invalid='ignore'):
        price_vs_max = np.where(close != 0, (price_max_10 - close) / close * 100, 0)
    rsi_vs_max = rsi_max_10 - rsi_7
    features['rsi_divergence_bearish'] = np.clip(price_vs_max - rsi_vs_max / 10, -20, 20)

    price_min_10 = _rolling_min(close, 10)
    rsi_min_10 = _rolling_min(rsi_7, 10)
    with np.errstate(divide='ignore', invalid='ignore'):
        price_vs_min = np.where(close != 0, (close - price_min_10) / close * 100, 0)
    rsi_vs_min = rsi_7 - rsi_min_10
    features['rsi_divergence_bullish'] = np.clip(rsi_vs_min / 10 - price_vs_min, -20, 20)

    return features


def _calc_volume_features(close: np.ndarray, high: np.ndarray, low: np.ndarray, volume: np.ndarray) -> Dict[str, np.ndarray]:
    """Calcula indicadores de volumen."""
    features = {}

    # Volume ratio vs SMA
    for period in [10, 20, 50]:
        vol_sma = _sma(volume, period)
        with np.errstate(divide='ignore', invalid='ignore'):
            features[f'volume_ratio_{period}'] = np.where(vol_sma != 0, volume / vol_sma, 1.0)

    # Volume change
    features['volume_change_pct'] = _pct_change(volume) * 100

    # OBV normalizado
    obv = _obv(close, volume)
    obv_sma = _sma(obv, 20)
    with np.errstate(divide='ignore', invalid='ignore'):
        features['obv_ratio'] = np.where(obv_sma != 0, obv / obv_sma, 1.0)

    # MFI
    for period in [14, 21]:
        features[f'mfi_{period}'] = _mfi(high, low, close, volume, period)

    # CMF
    for period in [20, 21]:
        features[f'cmf_{period}'] = _cmf(high, low, close, volume, period) * 100

    # VWAP deviation
    vwap = _vwap(high, low, close, volume, 20)
    with np.errstate(divide='ignore', invalid='ignore'):
        features['vwap_dev_pct'] = np.where(vwap != 0, ((close - vwap) / vwap) * 100, 0)

    # Force Index normalizado
    vol_sma_20 = _sma(volume, 20)
    force_raw = _diff(close) * volume
    with np.errstate(divide='ignore', invalid='ignore'):
        force_norm = force_raw / (close * np.where(vol_sma_20 != 0, vol_sma_20, 1))
    features['force_index_norm'] = np.clip(_ema(force_norm, 13) * 100, -10, 10)

    # EMV (Ease of Movement) normalizado
    dm = ((high + low) / 2) - ((np.roll(high, 1) + np.roll(low, 1)) / 2)
    dm[0] = 0
    with np.errstate(divide='ignore', invalid='ignore'):
        dm_pct = np.where(close != 0, dm / close * 100, 0)
        hl_range_pct = np.where(close != 0, (high - low) / close * 100, 0)
        vol_ratio = volume / np.where(vol_sma_20 != 0, vol_sma_20, 1)
        emv_denom = vol_ratio * np.where(hl_range_pct != 0, hl_range_pct, 1)
        emv_norm = np.where(emv_denom != 0, dm_pct / emv_denom, 0)
    features['emv_norm'] = np.clip(emv_norm, -5, 5)
    features['emv_sma'] = _sma(features['emv_norm'], 14)

    # VW MACD normalizado
    vol_price = close * volume
    vol_12 = _rolling_sum(volume, 12)
    vol_26 = _rolling_sum(volume, 26)
    with np.errstate(divide='ignore', invalid='ignore'):
        vwma_12 = np.where(vol_12 != 0, _rolling_sum(vol_price, 12) / vol_12, close)
        vwma_26 = np.where(vol_26 != 0, _rolling_sum(vol_price, 26) / vol_26, close)
        features['vw_macd_pct'] = np.clip(np.where(close != 0, (vwma_12 - vwma_26) / close * 100, 0), -10, 10)

    # Volume momentum y cambio
    features['vol_momentum'] = np.clip(features['volume_ratio_20'], 0, 5)
    features['vol_change_5_pct'] = np.clip(_pct_change(volume, 5) * 100, -100, 200)

    return features


def _calc_trend_features(close: np.ndarray, high: np.ndarray, low: np.ndarray) -> Dict[str, np.ndarray]:
    """Calcula indicadores de tendencia."""
    features = {}

    # EMAs - desviación del precio
    emas = {}
    for period in [9, 21, 50, 100, 200]:
        ema = _ema(close, period)
        emas[period] = ema
        with np.errstate(divide='ignore', invalid='ignore'):
            features[f'ema_{period}_dev_pct'] = np.where(ema != 0, ((close - ema) / ema) * 100, 0)

    # SMAs - desviación del precio
    smas = {}
    for period in [20, 50, 100, 200]:
        sma = _sma(close, period)
        smas[period] = sma
        with np.errstate(divide='ignore', invalid='ignore'):
            features[f'sma_{period}_dev_pct'] = np.where(sma != 0, ((close - sma) / sma) * 100, 0)

    # Pendiente de EMAs
    for period in [21, 50, 200]:
        features[f'ema_{period}_slope_pct'] = _pct_change(emas[period], 5) * 100

    # Cruces de medias
    with np.errstate(divide='ignore', invalid='ignore'):
        features['ema_9_21_diff_pct'] = np.where(emas[21] != 0, ((emas[9] - emas[21]) / emas[21]) * 100, 0)
        features['ema_21_50_diff_pct'] = np.where(emas[50] != 0, ((emas[21] - emas[50]) / emas[50]) * 100, 0)
        features['ema_50_200_diff_pct'] = np.where(emas[200] != 0, ((emas[50] - emas[200]) / emas[200]) * 100, 0)

    # Ichimoku completo
    tenkan = (_rolling_max(high, 9) + _rolling_min(low, 9)) / 2
    kijun = (_rolling_max(high, 26) + _rolling_min(low, 26)) / 2
    senkou_a = (tenkan + kijun) / 2
    high_52 = _rolling_max(high, 52)
    low_52 = _rolling_min(low, 52)
    senkou_b = (high_52 + low_52) / 2

    with np.errstate(divide='ignore', invalid='ignore'):
        features['ichimoku_tk_diff_pct'] = np.where(kijun != 0, ((tenkan - kijun) / kijun) * 100, 0)
        features['ichimoku_price_vs_cloud_pct'] = np.where(senkou_a != 0, ((close - senkou_a) / senkou_a) * 100, 0)
        features['ichimoku_cloud_thickness_pct'] = np.where(close != 0, ((senkou_a - senkou_b) / close) * 100, 0)

    # Supertrend
    supertrend, st_direction = _supertrend(high, low, close, 10, 3.0)
    with np.errstate(divide='ignore', invalid='ignore'):
        features['supertrend_dev_pct'] = np.where(supertrend != 0, ((close - supertrend) / supertrend) * 100, 0)
    features['supertrend_direction'] = st_direction

    # Parabolic SAR
    psar = _parabolic_sar(high, low, close)
    with np.errstate(divide='ignore', invalid='ignore'):
        features['psar_dev_pct'] = np.where(psar != 0, ((close - psar) / psar) * 100, 0)

    # Aroon
    aroon_up, aroon_down = _aroon(high, low, 25)
    features['aroon_up_25'] = aroon_up
    features['aroon_down_25'] = aroon_down
    features['aroon_oscillator'] = aroon_up - aroon_down

    # TRIX
    features['trix_14'] = _trix(close, 14)

    # DPO (Detrended Price Oscillator)
    features['dpo_20_pct'] = _dpo(close, 20)

    # Vortex Indicator
    vi_plus, vi_minus = _vortex(high, low, close, 14)
    features['vortex_plus_14'] = vi_plus
    features['vortex_minus_14'] = vi_minus
    features['vortex_diff'] = vi_plus - vi_minus

    # Mass Index
    features['mass_index_25'] = _mass_index(high, low, 9, 25)

    # Linear regression slope
    for period in [14, 50]:
        features[f'lr_slope_{period}_pct'] = _lr_slope(close, period)

    # Posición en rango
    for period in [50, 100, 200]:
        high_max = _rolling_max(high, period)
        low_min = _rolling_min(low, period)
        with np.errstate(divide='ignore', invalid='ignore'):
            range_size = high_max - low_min
            features[f'position_in_range_{period}'] = np.where(
                range_size != 0,
                ((close - low_min) / range_size) * 100,
                50
            )

    return features


def _calc_volatility_features(close: np.ndarray, high: np.ndarray, low: np.ndarray) -> Dict[str, np.ndarray]:
    """Calcula indicadores de volatilidad."""
    features = {}

    # ATR como porcentaje
    atr_14 = None
    for period in [7, 14, 21]:
        atr = _atr(high, low, close, period)
        if period == 14:
            atr_14 = atr
        with np.errstate(divide='ignore', invalid='ignore'):
            features[f'atr_{period}_pct'] = np.where(close != 0, (atr / close) * 100, 0)

    # Volatilidad histórica
    returns = _pct_change(close)
    for period in [10, 20, 50]:
        features[f'volatility_{period}'] = _rolling_std(returns, period) * np.sqrt(252) * 100

    # Volatilidad ratio
    vol_short = _rolling_std(returns, 10)
    vol_long = _rolling_std(returns, 50)
    with np.errstate(divide='ignore', invalid='ignore'):
        features['volatility_ratio'] = np.where(vol_long != 0, vol_short / vol_long, 1.0)

    # Bollinger Bands
    sma_20 = _sma(close, 20)
    std_20 = _rolling_std(close, 20)
    bb_upper = sma_20 + 2 * std_20
    bb_lower = sma_20 - 2 * std_20

    with np.errstate(divide='ignore', invalid='ignore'):
        features['bb_width_20_pct'] = np.where(sma_20 != 0, ((bb_upper - bb_lower) / sma_20) * 100, 0)
        bb_range = bb_upper - bb_lower
        features['bb_position_20'] = np.where(bb_range != 0, ((close - bb_lower) / bb_range) * 100, 50)
        features['bb_upper_dev_20_pct'] = np.where(close != 0, ((bb_upper - close) / close) * 100, 0)
        features['bb_lower_dev_20_pct'] = np.where(close != 0, ((close - bb_lower) / close) * 100, 0)

    # Keltner Channels
    kc_mid = _ema(close, 20)
    kc_atr = _atr(high, low, close, 20)
    kc_upper = kc_mid + 2.0 * kc_atr
    kc_lower = kc_mid - 2.0 * kc_atr

    with np.errstate(divide='ignore', invalid='ignore'):
        features['kc_width_pct'] = np.where(kc_mid != 0, ((kc_upper - kc_lower) / kc_mid) * 100, 0)
        kc_range = kc_upper - kc_lower
        features['kc_position'] = np.where(kc_range != 0, ((close - kc_lower) / kc_range) * 100, 50)

    # Donchian Channels
    for period in [10, 20, 55]:
        dc_upper = _rolling_max(high, period)
        dc_lower = _rolling_min(low, period)
        with np.errstate(divide='ignore', invalid='ignore'):
            features[f'dc_width_{period}_pct'] = np.where(close != 0, ((dc_upper - dc_lower) / close) * 100, 0)
            dc_range = dc_upper - dc_lower
            features[f'dc_position_{period}'] = np.where(dc_range != 0, ((close - dc_lower) / dc_range) * 100, 50)

    # True Range como porcentaje
    tr = _true_range(high, low, close)
    with np.errstate(divide='ignore', invalid='ignore'):
        features['tr_pct'] = np.where(close != 0, (tr / close) * 100, 0)

    # Rango diario
    with np.errstate(divide='ignore', invalid='ignore'):
        features['daily_range_pct'] = np.where(close != 0, ((high - low) / close) * 100, 0)

    # Ulcer Index
    features['ulcer_index_14'] = _ulcer_index(close, 14)

    # Choppiness Index
    features['choppiness_14'] = _choppiness(high, low, close, 14)

    # ATR expansion
    if atr_14 is not None:
        atr_14_sma = _sma(atr_14, 100)
        with np.errstate(divide='ignore', invalid='ignore'):
            features['atr_expansion'] = np.where(atr_14_sma != 0, atr_14 / atr_14_sma, 1.0)

    # Range std
    range_pct = (high - low) / np.where(close != 0, close, 1)
    features['range_std'] = _rolling_std(range_pct, 20) * 100

    # Squeeze indicator (BB inside KC)
    features['squeeze_on'] = ((bb_lower > kc_lower) & (bb_upper < kc_upper)).astype(float)

    return features


def _calc_statistical_features(
    close: np.ndarray,
    high: np.ndarray,
    low: np.ndarray,
    open_price: np.ndarray,
    volume: np.ndarray,
    include_slow: bool = False
) -> Dict[str, np.ndarray]:
    """Calcula indicadores estadísticos."""
    features = {}

    returns = _pct_change(close)

    # Skewness y Kurtosis (vectorizado)
    for period in [20, 50]:
        features[f'return_skewness_{period}'] = _rolling_skew(returns, period)
        features[f'return_kurtosis_{period}'] = _rolling_kurt(returns, period)

    # Z-score
    for period in [20, 50]:
        mean = _sma(close, period)
        std = _rolling_std(close, period)
        with np.errstate(divide='ignore', invalid='ignore'):
            features[f'price_zscore_{period}'] = np.where(std != 0, (close - mean) / std, 0)

    # Régimen de mercado
    sma_50 = _sma(close, 50)
    sma_200 = _sma(close, 200)

    bull_strong = (close > sma_200) & (sma_50 > sma_200)
    bull_weak = (close > sma_200) & (sma_50 <= sma_200)
    bear_strong = (close <= sma_200) & (sma_50 < sma_200)

    features['regime_trend'] = np.select(
        [bull_strong, bull_weak, bear_strong],
        [3, 2, 0],
        default=1
    ).astype(float)

    # Gap analysis
    gap = open_price - np.roll(close, 1)
    gap[0] = 0
    with np.errstate(divide='ignore', invalid='ignore'):
        prev_close = np.roll(close, 1)
        prev_close[0] = close[0]
        features['gap_pct'] = np.where(prev_close != 0, (gap / prev_close) * 100, 0)

    # Ratio de velas alcistas
    bullish = (close > open_price).astype(float)
    for period in [10, 20, 50]:
        features[f'bullish_ratio_{period}'] = _sma(bullish, period) * 100

    # Body ratio
    body = np.abs(close - open_price)
    total_range = high - low
    with np.errstate(divide='ignore', invalid='ignore'):
        features['body_ratio'] = np.where(total_range != 0, body / total_range, 0.5)

    # Distancia al máximo/mínimo
    for period in [20, 50]:
        high_max = _rolling_max(high, period)
        low_min = _rolling_min(low, period)
        with np.errstate(divide='ignore', invalid='ignore'):
            features[f'dist_from_high_{period}_pct'] = np.where(close != 0, ((high_max - close) / close) * 100, 0)
            features[f'dist_from_low_{period}_pct'] = np.where(close != 0, ((close - low_min) / close) * 100, 0)

    # Eficiencia del precio
    for period in [10, 20]:
        direct_dist = np.abs(close - np.roll(close, period))
        direct_dist[:period] = 0
        path_dist = _rolling_sum(np.abs(_diff(close)), period)
        with np.errstate(divide='ignore', invalid='ignore'):
            features[f'price_efficiency_{period}'] = np.where(path_dist != 0, direct_dist / path_dist, 0.5)

    # Volatilidad intrabar
    with np.errstate(divide='ignore', invalid='ignore'):
        features['intrabar_volatility'] = np.where(open_price != 0, ((high - low) / open_price) * 100, 0)

    # Returns para períodos cortos
    for period in [1, 3, 5, 10, 20]:
        features[f'return_{period}'] = np.clip(_pct_change(close, period) * 100, -50, 50)

    # Consecutive green/red candles
    is_green = close > open_price
    is_red = close < open_price
    features['consecutive_green'] = np.clip(_consecutive_count(is_green), 0, 20).astype(float)
    features['consecutive_red'] = np.clip(_consecutive_count(is_red), 0, 20).astype(float)

    # Bars since local max/min (sin look-ahead)
    local_max = (np.roll(high, 1) > np.roll(high, 2)) & (np.roll(high, 1) > high)
    local_max[:2] = False
    features['bars_since_local_max'] = np.clip(_bars_since(local_max), 0, 100).astype(float)

    local_min = (np.roll(low, 1) < np.roll(low, 2)) & (np.roll(low, 1) < low)
    local_min[:2] = False
    features['bars_since_local_min'] = np.clip(_bars_since(local_min), 0, 100).astype(float)

    # Candlestick patterns
    with np.errstate(divide='ignore', invalid='ignore'):
        body_size = np.abs(close - open_price)
        features['body_size_pct'] = np.clip(np.where(close != 0, body_size / close * 100, 0), 0, 10)

        min_oc = np.minimum(open_price, close)
        max_oc = np.maximum(open_price, close)
        features['lower_shadow_pct'] = np.clip(np.where(close != 0, (min_oc - low) / close * 100, 0), 0, 10)
        features['upper_shadow_pct'] = np.clip(np.where(close != 0, (high - max_oc) / close * 100, 0), 0, 10)

    # Drawdown y Runup
    rolling_max_20 = _rolling_max(close, 20)
    rolling_min_20 = _rolling_min(close, 20)
    with np.errstate(divide='ignore', invalid='ignore'):
        features['drawdown_pct'] = np.clip(np.where(rolling_max_20 != 0, (close - rolling_max_20) / rolling_max_20 * 100, 0), -50, 0)
        features['runup_pct'] = np.clip(np.where(rolling_min_20 != 0, (close - rolling_min_20) / rolling_min_20 * 100, 0), 0, 100)

    # Range position adicional (10 y 20 períodos con dist_to_min/max)
    for n in [10, 20]:
        min_n = _rolling_min(low, n)
        max_n = _rolling_max(high, n)
        range_n = max_n - min_n
        with np.errstate(divide='ignore', invalid='ignore'):
            features[f'range_position_{n}'] = np.where(range_n != 0, (close - min_n) / range_n, 0.5)
            features[f'dist_to_min_{n}_pct'] = np.clip(np.where(close != 0, (close - min_n) / close * 100, 0), 0, 50)
            features[f'dist_to_max_{n}_pct'] = np.clip(np.where(close != 0, (max_n - close) / close * 100, 0), 0, 50)

    # Dist to BB en ATRs
    atr_14 = _atr(high, low, close, 14)
    sma_20 = _sma(close, 20)
    std_20 = _rolling_std(close, 20)
    bb_upper = sma_20 + 2 * std_20
    bb_lower = sma_20 - 2 * std_20
    with np.errstate(divide='ignore', invalid='ignore'):
        features['dist_to_lower_bb_atr'] = np.clip(np.where(atr_14 != 0, (close - bb_lower) / atr_14, 0), -10, 10)
        features['dist_to_upper_bb_atr'] = np.clip(np.where(atr_14 != 0, (bb_upper - close) / atr_14, 0), -10, 10)

    # Indicadores lentos (opcional)
    if include_slow:
        # Autocorrelación (simplificada)
        for lag in [1, 5]:
            features[f'return_autocorr_lag{lag}'] = _rolling_autocorr(returns, 50, lag)

    return features


def _consecutive_count(condition: np.ndarray) -> np.ndarray:
    """Cuenta elementos consecutivos donde condition es True."""
    n = len(condition)
    result = np.zeros(n)
    count = 0
    for i in range(n):
        if condition[i]:
            count += 1
            result[i] = count
        else:
            count = 0
            result[i] = 0
    return result


def _bars_since(condition: np.ndarray) -> np.ndarray:
    """Cuenta barras desde que condition fue True por última vez."""
    n = len(condition)
    result = np.zeros(n)
    bars = 0
    for i in range(n):
        if condition[i]:
            bars = 0
        else:
            bars += 1
        result[i] = bars
    return result


# ============== Funciones auxiliares vectorizadas ==============

def _diff(arr: np.ndarray) -> np.ndarray:
    """Diferencia simple."""
    result = np.empty_like(arr)
    result[0] = 0
    result[1:] = arr[1:] - arr[:-1]
    return result


def _pct_change(arr: np.ndarray, periods: int = 1) -> np.ndarray:
    """Cambio porcentual."""
    shifted = np.roll(arr, periods)
    shifted[:periods] = arr[:periods]
    with np.errstate(divide='ignore', invalid='ignore'):
        result = np.where(shifted != 0, (arr - shifted) / shifted, 0)
    result[:periods] = 0
    return result


def _sma(arr: np.ndarray, period: int) -> np.ndarray:
    """Simple Moving Average."""
    result = np.empty_like(arr)
    result[:period-1] = np.nan
    cumsum = np.cumsum(arr)
    result[period-1:] = (cumsum[period-1:] - np.concatenate([[0], cumsum[:-period]])) / period
    return np.nan_to_num(result, nan=arr[0] if len(arr) > 0 else 0)


def _ema(arr: np.ndarray, period: int) -> np.ndarray:
    """Exponential Moving Average - usando scipy lfilter para vectorización."""
    from scipy.signal import lfilter
    alpha = 2.0 / (period + 1)
    # lfilter implementa IIR filter: y[n] = alpha*x[n] + (1-alpha)*y[n-1]
    b = [alpha]
    a = [1, -(1 - alpha)]
    # Inicializar con el primer valor
    zi = np.array([arr[0] * (1 - alpha)])
    result, _ = lfilter(b, a, arr, zi=zi)
    return result


def _rolling_std(arr: np.ndarray, period: int) -> np.ndarray:
    """Rolling standard deviation - vectorizado."""
    n = len(arr)
    result = np.zeros(n)

    # Usar fórmula: std = sqrt(E[X^2] - E[X]^2)
    cumsum = np.cumsum(arr)
    cumsum_sq = np.cumsum(arr ** 2)

    # Calcular medias móviles
    sum_window = np.zeros(n)
    sum_sq_window = np.zeros(n)

    sum_window[period-1:] = cumsum[period-1:] - np.concatenate([[0], cumsum[:-period]])
    sum_sq_window[period-1:] = cumsum_sq[period-1:] - np.concatenate([[0], cumsum_sq[:-period]])

    mean = sum_window / period
    mean_sq = sum_sq_window / period

    variance = mean_sq - mean ** 2
    variance = np.maximum(variance, 0)  # Evitar negativos por errores numéricos

    result[period-1:] = np.sqrt(variance[period-1:])

    return result


def _rolling_max(arr: np.ndarray, period: int) -> np.ndarray:
    """Rolling maximum - usando stride tricks."""
    from numpy.lib.stride_tricks import sliding_window_view

    n = len(arr)
    result = np.empty(n)

    # Primeros elementos
    for i in range(min(period, n)):
        result[i] = np.max(arr[:i+1])

    if n > period:
        # Usar sliding window para el resto
        windows = sliding_window_view(arr, period)
        result[period-1:] = np.max(windows, axis=1)

    return result


def _rolling_min(arr: np.ndarray, period: int) -> np.ndarray:
    """Rolling minimum - usando stride tricks."""
    from numpy.lib.stride_tricks import sliding_window_view

    n = len(arr)
    result = np.empty(n)

    # Primeros elementos
    for i in range(min(period, n)):
        result[i] = np.min(arr[:i+1])

    if n > period:
        # Usar sliding window para el resto
        windows = sliding_window_view(arr, period)
        result[period-1:] = np.min(windows, axis=1)

    return result


def _rolling_sum(arr: np.ndarray, period: int) -> np.ndarray:
    """Rolling sum."""
    result = np.empty_like(arr)
    cumsum = np.cumsum(arr)
    result[:period-1] = cumsum[:period-1]
    result[period-1:] = cumsum[period-1:] - np.concatenate([[0], cumsum[:-period]])
    return result


def _rolling_skew(arr: np.ndarray, period: int) -> np.ndarray:
    """Rolling skewness - vectorizado con fórmula directa."""
    from numpy.lib.stride_tricks import sliding_window_view

    n = len(arr)
    result = np.zeros(n)

    if n < period:
        return result

    windows = sliding_window_view(arr, period)

    # Calcular skewness: E[(X-mu)^3] / sigma^3
    means = np.mean(windows, axis=1)
    stds = np.std(windows, axis=1)

    # Evitar división por cero
    valid = stds > 1e-10

    # Calcular tercer momento centralizado
    centered = windows - means[:, np.newaxis]
    m3 = np.mean(centered ** 3, axis=1)

    result[period-1:] = np.where(valid, m3 / (stds ** 3 + 1e-10), 0)

    return result


def _rolling_kurt(arr: np.ndarray, period: int) -> np.ndarray:
    """Rolling kurtosis - vectorizado con fórmula directa."""
    from numpy.lib.stride_tricks import sliding_window_view

    n = len(arr)
    result = np.zeros(n)

    if n < period:
        return result

    windows = sliding_window_view(arr, period)

    # Calcular kurtosis: E[(X-mu)^4] / sigma^4 - 3 (excess kurtosis)
    means = np.mean(windows, axis=1)
    stds = np.std(windows, axis=1)

    # Evitar división por cero
    valid = stds > 1e-10

    # Calcular cuarto momento centralizado
    centered = windows - means[:, np.newaxis]
    m4 = np.mean(centered ** 4, axis=1)

    result[period-1:] = np.where(valid, m4 / (stds ** 4 + 1e-10) - 3, 0)

    return result


def _rolling_autocorr(arr: np.ndarray, period: int, lag: int) -> np.ndarray:
    """Rolling autocorrelation simplificada."""
    result = np.zeros_like(arr)
    for i in range(period + lag - 1, len(arr)):
        window = arr[i-period+1:i+1]
        if len(window) > lag:
            x = window[:-lag]
            y = window[lag:]
            if np.std(x) > 0 and np.std(y) > 0:
                result[i] = np.corrcoef(x, y)[0, 1]
    return np.nan_to_num(result)


# ============== Indicadores específicos ==============

def _rsi(close: np.ndarray, period: int = 14) -> np.ndarray:
    """RSI (0-100)."""
    delta = _diff(close)
    gain = np.where(delta > 0, delta, 0)
    loss = np.where(delta < 0, -delta, 0)

    avg_gain = _ema(gain, period)
    avg_loss = _ema(loss, period)

    with np.errstate(divide='ignore', invalid='ignore'):
        rs = np.where(avg_loss != 0, avg_gain / avg_loss, 100)
        rsi = 100 - (100 / (1 + rs))

    return np.clip(rsi, 0, 100)


def _ultimate_oscillator(high: np.ndarray, low: np.ndarray, close: np.ndarray) -> np.ndarray:
    """Ultimate Oscillator (0-100)."""
    prev_close = np.roll(close, 1)
    prev_close[0] = close[0]

    # Buying Pressure
    bp = close - np.minimum(low, prev_close)

    # True Range
    tr = np.maximum(high, prev_close) - np.minimum(low, prev_close)

    with np.errstate(divide='ignore', invalid='ignore'):
        tr_7 = _rolling_sum(tr, 7)
        tr_14 = _rolling_sum(tr, 14)
        tr_28 = _rolling_sum(tr, 28)

        avg7 = np.where(tr_7 != 0, _rolling_sum(bp, 7) / tr_7, 0.5)
        avg14 = np.where(tr_14 != 0, _rolling_sum(bp, 14) / tr_14, 0.5)
        avg28 = np.where(tr_28 != 0, _rolling_sum(bp, 28) / tr_28, 0.5)

    uo = 100 * ((4 * avg7) + (2 * avg14) + avg28) / 7
    return np.clip(np.nan_to_num(uo, nan=50), 0, 100)


def _kst(close: np.ndarray) -> tuple:
    """KST - Know Sure Thing."""
    roc1 = _pct_change(close, 10)
    roc2 = _pct_change(close, 15)
    roc3 = _pct_change(close, 20)
    roc4 = _pct_change(close, 30)

    kst = (_sma(roc1, 10) * 1 + _sma(roc2, 10) * 2 +
           _sma(roc3, 10) * 3 + _sma(roc4, 15) * 4) * 100
    kst_signal = _sma(kst, 9)

    return kst, kst_signal


def _stochastic(high: np.ndarray, low: np.ndarray, close: np.ndarray, k_period: int = 14, d_period: int = 3) -> tuple:
    """Stochastic K y D (0-100)."""
    lowest_low = _rolling_min(low, k_period)
    highest_high = _rolling_max(high, k_period)

    with np.errstate(divide='ignore', invalid='ignore'):
        range_hl = highest_high - lowest_low
        stoch_k = np.where(range_hl != 0, ((close - lowest_low) / range_hl) * 100, 50)

    stoch_d = _sma(stoch_k, d_period)

    return np.clip(stoch_k, 0, 100), np.clip(stoch_d, 0, 100)


def _williams_r(high: np.ndarray, low: np.ndarray, close: np.ndarray, period: int = 14) -> np.ndarray:
    """Williams %R (-100 a 0)."""
    highest_high = _rolling_max(high, period)
    lowest_low = _rolling_min(low, period)

    with np.errstate(divide='ignore', invalid='ignore'):
        range_hl = highest_high - lowest_low
        wr = np.where(range_hl != 0, ((highest_high - close) / range_hl) * -100, -50)

    return np.clip(wr, -100, 0)


def _roc(close: np.ndarray, period: int) -> np.ndarray:
    """Rate of Change."""
    return _pct_change(close, period) * 100


def _momentum_pct(close: np.ndarray, period: int) -> np.ndarray:
    """Momentum como porcentaje."""
    return _pct_change(close, period) * 100


def _cci(high: np.ndarray, low: np.ndarray, close: np.ndarray, period: int = 20) -> np.ndarray:
    """CCI - vectorizado."""
    from numpy.lib.stride_tricks import sliding_window_view

    tp = (high + low + close) / 3
    sma_tp = _sma(tp, period)

    n = len(tp)
    mad = np.zeros(n)

    if n >= period:
        windows = sliding_window_view(tp, period)
        means = np.mean(windows, axis=1)
        mad[period-1:] = np.mean(np.abs(windows - means[:, np.newaxis]), axis=1)

    with np.errstate(divide='ignore', invalid='ignore'):
        cci = np.where(mad != 0, (tp - sma_tp) / (0.015 * mad), 0)

    return cci


def _macd(close: np.ndarray, fast: int = 12, slow: int = 26, signal: int = 9) -> tuple:
    """MACD, Signal, Histogram."""
    ema_fast = _ema(close, fast)
    ema_slow = _ema(close, slow)

    macd = ema_fast - ema_slow
    signal_line = _ema(macd, signal)
    histogram = macd - signal_line

    return macd, signal_line, histogram


def _true_range(high: np.ndarray, low: np.ndarray, close: np.ndarray) -> np.ndarray:
    """True Range."""
    prev_close = np.roll(close, 1)
    prev_close[0] = close[0]

    tr1 = high - low
    tr2 = np.abs(high - prev_close)
    tr3 = np.abs(low - prev_close)

    return np.maximum(np.maximum(tr1, tr2), tr3)


def _atr(high: np.ndarray, low: np.ndarray, close: np.ndarray, period: int = 14) -> np.ndarray:
    """Average True Range."""
    tr = _true_range(high, low, close)
    return _ema(tr, period)


def _adx(high: np.ndarray, low: np.ndarray, close: np.ndarray, period: int = 14) -> np.ndarray:
    """ADX (0-100)."""
    plus_di, minus_di = _directional_indicators(high, low, close, period)

    with np.errstate(divide='ignore', invalid='ignore'):
        di_sum = plus_di + minus_di
        dx = np.where(di_sum != 0, (np.abs(plus_di - minus_di) / di_sum) * 100, 0)

    adx = _ema(dx, period)
    return np.clip(adx, 0, 100)


def _directional_indicators(high: np.ndarray, low: np.ndarray, close: np.ndarray, period: int = 14) -> tuple:
    """+DI y -DI (0-100)."""
    tr = _true_range(high, low, close)

    up_move = _diff(high)
    down_move = -_diff(low)

    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0)

    atr = _ema(tr, period)
    plus_dm_smooth = _ema(plus_dm, period)
    minus_dm_smooth = _ema(minus_dm, period)

    with np.errstate(divide='ignore', invalid='ignore'):
        plus_di = np.where(atr != 0, 100 * (plus_dm_smooth / atr), 0)
        minus_di = np.where(atr != 0, 100 * (minus_dm_smooth / atr), 0)

    return np.clip(plus_di, 0, 100), np.clip(minus_di, 0, 100)


def _obv(close: np.ndarray, volume: np.ndarray) -> np.ndarray:
    """On-Balance Volume."""
    direction = np.sign(_diff(close))
    return np.cumsum(direction * volume)


def _mfi(high: np.ndarray, low: np.ndarray, close: np.ndarray, volume: np.ndarray, period: int = 14) -> np.ndarray:
    """Money Flow Index (0-100)."""
    tp = (high + low + close) / 3
    mf = tp * volume

    tp_diff = _diff(tp)
    pos_mf = np.where(tp_diff > 0, mf, 0)
    neg_mf = np.where(tp_diff < 0, mf, 0)

    pos_sum = _rolling_sum(pos_mf, period)
    neg_sum = _rolling_sum(neg_mf, period)

    with np.errstate(divide='ignore', invalid='ignore'):
        mfr = np.where(neg_sum != 0, pos_sum / neg_sum, 100)
        mfi = 100 - (100 / (1 + mfr))

    return np.clip(mfi, 0, 100)


def _cmf(high: np.ndarray, low: np.ndarray, close: np.ndarray, volume: np.ndarray, period: int = 20) -> np.ndarray:
    """Chaikin Money Flow (-1 a 1)."""
    hl_range = high - low
    with np.errstate(divide='ignore', invalid='ignore'):
        clv = np.where(hl_range != 0, ((close - low) - (high - close)) / hl_range, 0)

    mfv = clv * volume

    mfv_sum = _rolling_sum(mfv, period)
    vol_sum = _rolling_sum(volume, period)

    with np.errstate(divide='ignore', invalid='ignore'):
        cmf = np.where(vol_sum != 0, mfv_sum / vol_sum, 0)

    return np.clip(cmf, -1, 1)


def _vwap(high: np.ndarray, low: np.ndarray, close: np.ndarray, volume: np.ndarray, period: int = 20) -> np.ndarray:
    """VWAP rolling."""
    tp = (high + low + close) / 3
    tp_vol = _rolling_sum(tp * volume, period)
    vol_sum = _rolling_sum(volume, period)

    with np.errstate(divide='ignore', invalid='ignore'):
        vwap = np.where(vol_sum != 0, tp_vol / vol_sum, close)

    return vwap


def _aroon(high: np.ndarray, low: np.ndarray, period: int = 25) -> tuple:
    """Aroon Up y Down (0-100) - vectorizado."""
    from numpy.lib.stride_tricks import sliding_window_view

    n = len(high)
    aroon_up = np.zeros(n)
    aroon_down = np.zeros(n)

    if n <= period:
        return aroon_up, aroon_down

    # Crear ventanas deslizantes (n - period, period + 1)
    high_windows = sliding_window_view(high, period + 1)
    low_windows = sliding_window_view(low, period + 1)

    # argmax/argmin retorna posición del máximo/mínimo desde el inicio de la ventana
    # days_since = period - argmax (donde argmax es 0 si el máximo está al inicio)
    high_argmax = np.argmax(high_windows, axis=1)
    low_argmin = np.argmin(low_windows, axis=1)

    # Aroon Up = ((period - days_since_high) / period) * 100
    # days_since_high = period - position_of_max
    # Si el máximo está en la última posición (period), days_since = 0, aroon_up = 100
    aroon_up[period:] = (high_argmax / period) * 100
    aroon_down[period:] = (low_argmin / period) * 100

    return aroon_up, aroon_down


def _choppiness(high: np.ndarray, low: np.ndarray, close: np.ndarray, period: int = 14) -> np.ndarray:
    """Choppiness Index (0-100)."""
    tr = _true_range(high, low, close)
    atr_sum = _rolling_sum(tr, period)

    high_max = _rolling_max(high, period)
    low_min = _rolling_min(low, period)

    with np.errstate(divide='ignore', invalid='ignore'):
        range_hl = high_max - low_min
        chop = np.where(
            range_hl != 0,
            100 * np.log10(atr_sum / range_hl) / np.log10(period),
            50
        )

    return np.clip(chop, 0, 100)


def _supertrend(high: np.ndarray, low: np.ndarray, close: np.ndarray, period: int = 10, multiplier: float = 3.0) -> tuple:
    """Calcula Supertrend."""
    atr = _atr(high, low, close, period)
    hl2 = (high + low) / 2

    upper_band = hl2 + (multiplier * atr)
    lower_band = hl2 - (multiplier * atr)

    n = len(close)
    supertrend = np.empty(n)
    direction = np.empty(n)

    supertrend[0] = upper_band[0]
    direction[0] = 1

    for i in range(1, n):
        if close[i] > supertrend[i-1]:
            if direction[i-1] == 1:
                supertrend[i] = max(lower_band[i], supertrend[i-1])
            else:
                supertrend[i] = lower_band[i]
            direction[i] = 1
        else:
            if direction[i-1] == -1:
                supertrend[i] = min(upper_band[i], supertrend[i-1])
            else:
                supertrend[i] = upper_band[i]
            direction[i] = -1

    return supertrend, direction


def _parabolic_sar(high: np.ndarray, low: np.ndarray, close: np.ndarray, af_start: float = 0.02, af_max: float = 0.2) -> np.ndarray:
    """Calcula Parabolic SAR."""
    n = len(close)
    psar = np.empty(n)
    psar[0] = low[0]

    bull = True
    af = af_start
    ep = high[0]

    for i in range(1, n):
        if bull:
            psar[i] = psar[i-1] + af * (ep - psar[i-1])
            psar[i] = min(psar[i], low[i-1], low[i-2] if i > 1 else low[i-1])

            if low[i] < psar[i]:
                bull = False
                psar[i] = ep
                af = af_start
                ep = low[i]
            else:
                if high[i] > ep:
                    ep = high[i]
                    af = min(af + af_start, af_max)
        else:
            psar[i] = psar[i-1] + af * (ep - psar[i-1])
            psar[i] = max(psar[i], high[i-1], high[i-2] if i > 1 else high[i-1])

            if high[i] > psar[i]:
                bull = True
                psar[i] = ep
                af = af_start
                ep = high[i]
            else:
                if low[i] < ep:
                    ep = low[i]
                    af = min(af + af_start, af_max)

    return psar


def _trix(close: np.ndarray, period: int = 14) -> np.ndarray:
    """Calcula TRIX (porcentaje)."""
    ema1 = _ema(close, period)
    ema2 = _ema(ema1, period)
    ema3 = _ema(ema2, period)

    trix = _pct_change(ema3) * 100
    return trix


def _dpo(close: np.ndarray, period: int = 20) -> np.ndarray:
    """Calcula DPO normalizado (porcentaje)."""
    shift_period = period // 2 + 1
    sma = _sma(close, period)

    # Shift close backward
    shifted_close = np.roll(close, shift_period)
    shifted_close[:shift_period] = close[:shift_period]

    dpo = shifted_close - sma
    with np.errstate(divide='ignore', invalid='ignore'):
        dpo_pct = np.where(sma != 0, (dpo / sma) * 100, 0)

    return dpo_pct


def _vortex(high: np.ndarray, low: np.ndarray, close: np.ndarray, period: int = 14) -> tuple:
    """Calcula Vortex Indicator."""
    tr = _true_range(high, low, close)

    # VM+ y VM-
    vm_plus = np.abs(high - np.roll(low, 1))
    vm_plus[0] = 0
    vm_minus = np.abs(low - np.roll(high, 1))
    vm_minus[0] = 0

    tr_sum = _rolling_sum(tr, period)
    vm_plus_sum = _rolling_sum(vm_plus, period)
    vm_minus_sum = _rolling_sum(vm_minus, period)

    with np.errstate(divide='ignore', invalid='ignore'):
        vi_plus = np.where(tr_sum != 0, vm_plus_sum / tr_sum, 1.0)
        vi_minus = np.where(tr_sum != 0, vm_minus_sum / tr_sum, 1.0)

    return vi_plus, vi_minus


def _mass_index(high: np.ndarray, low: np.ndarray, ema_period: int = 9, sum_period: int = 25) -> np.ndarray:
    """Calcula Mass Index."""
    hl_range = high - low
    ema1 = _ema(hl_range, ema_period)
    ema2 = _ema(ema1, ema_period)

    with np.errstate(divide='ignore', invalid='ignore'):
        ratio = np.where(ema2 != 0, ema1 / ema2, 1.0)

    mass_index = _rolling_sum(ratio, sum_period)
    return mass_index


def _lr_slope(close: np.ndarray, period: int) -> np.ndarray:
    """Calcula pendiente de regresión lineal normalizada."""
    from numpy.lib.stride_tricks import sliding_window_view

    n = len(close)
    result = np.zeros(n)

    if n < period:
        return result

    windows = sliding_window_view(close, period)
    x = np.arange(period)

    # Calcular pendiente vectorizada: slope = (n*sum(xy) - sum(x)*sum(y)) / (n*sum(x^2) - sum(x)^2)
    sum_x = np.sum(x)
    sum_x2 = np.sum(x ** 2)
    n_pts = period

    sum_y = np.sum(windows, axis=1)
    sum_xy = np.sum(windows * x, axis=1)

    denominator = n_pts * sum_x2 - sum_x ** 2
    slopes = (n_pts * sum_xy - sum_x * sum_y) / denominator

    # Normalizar como porcentaje
    means = np.mean(windows, axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        result[period-1:] = np.where(means != 0, (slopes / means) * 100, 0)

    return result


def _ulcer_index(close: np.ndarray, period: int = 14) -> np.ndarray:
    """Calcula Ulcer Index."""
    rolling_max = _rolling_max(close, period)

    with np.errstate(divide='ignore', invalid='ignore'):
        drawdown = np.where(rolling_max != 0, ((close - rolling_max) / rolling_max) * 100, 0)

    squared_dd = drawdown ** 2
    mean_sq_dd = _sma(squared_dd, period)

    return np.sqrt(np.maximum(mean_sq_dd, 0))


def get_feature_names(
    df: Optional[pd.DataFrame] = None,
    categories: Optional[List[str]] = None
) -> List[str]:
    """
    Retorna lista de nombres de features disponibles.
    """
    base_cols = {'open', 'high', 'low', 'close', 'volume', 'timestamp'}

    if df is not None:
        return [col for col in df.columns if col not in base_cols]

    feature_prefixes = {
        'momentum': ['rsi_', 'stoch_', 'williams_r_', 'roc_', 'momentum_', 'cci_', 'macd_', 'adx_', 'plus_di_', 'minus_di_', 'di_diff'],
        'volume': ['volume_ratio_', 'volume_change_', 'obv_', 'mfi_', 'cmf_', 'vwap_'],
        'trend': ['ema_', 'ichimoku_', 'aroon_', 'position_in_range_'],
        'volatility': ['atr_', 'volatility_', 'bb_', 'daily_range_', 'choppiness_'],
        'statistical': ['return_skewness_', 'return_kurtosis_', 'price_zscore_', 'regime_', 'gap_', 'bullish_ratio_', 'body_ratio', 'dist_from_', 'price_efficiency_', 'intrabar_'],
    }

    cats = categories if categories is not None else list(feature_prefixes.keys())

    features = []
    for category in cats:
        if category in feature_prefixes:
            features.extend(feature_prefixes[category])

    return features
