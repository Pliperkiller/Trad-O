"""
ML Feature Calculator for Min/Max probability models.

Calculates 130+ normalized features for the Random Forest models that predict
local minima and maxima. All features are price-scale invariant (expressed as
percentages, ratios, z-scores, or values between 0-100).
"""

import numpy as np
import pandas as pd
from typing import List


def _safe_divide(a: pd.Series, b: pd.Series, fill_value: float = 0) -> pd.Series:
    """Division that avoids infinities."""
    result = a / b
    result = result.replace([np.inf, -np.inf], fill_value)
    return result


def _calculate_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Calculate RSI indicator (0-100)."""
    delta = series.diff()
    gain = delta.where(delta > 0, 0).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = _safe_divide(gain, loss, fill_value=0)
    return 100 - (100 / (1 + rs))


def calculate_ml_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate all features needed by the ML min/max probability models.

    VERSION NORMALIZED - All features are price-scale invariant:
    - Percentages (%)
    - Ratios (unitless)
    - Values between 0 and 100
    - Z-scores

    This allows the model to work regardless of whether BTC is at $10,000 or $100,000.

    Args:
        df: DataFrame with OHLCV columns: open, high, low, close, volume
            Optionally includes 'timestamp' for time-based features

    Returns:
        DataFrame with all calculated features added

    Required columns in df:
        - open, high, low, close, volume

    Features calculated (grouped by category):
        1. Exhaustion indicators (MFI, CMF, Ultimate Oscillator, ROC)
        2. Momentum indicators (RSI, Stochastic RSI, CCI, TRIX, KST)
        3. Volume indicators (OBV ratio, Force Index, EMV, VW MACD)
        4. Market structure (ATR, ADX, DI, Keltner, Donchian, Ichimoku)
        5. ML features (Returns, Volatility, Skewness, Z-scores)
        6. Bollinger Bands
        7. Moving averages and distances
        8. Drawdown and Runup
        9. MACD
        10. Stochastic
        11. Price momentum
        12. Range position
        13. Volume ratio
        14. Candlestick patterns
        15. RSI divergence
        16. ATR ratio
        17. Time features (cyclical hour/day encoding)
    """
    df = df.copy()

    # Base price for normalization
    close = df['close']
    close_safe = close.replace(0, np.nan)

    # ===========================================
    # 1. EXHAUSTION INDICATORS (already normalized 0-100)
    # ===========================================

    # MFI - Money Flow Index (0-100)
    typical_price = (df['high'] + df['low'] + df['close']) / 3
    money_flow = typical_price * df['volume']
    positive_flow = money_flow.where(typical_price > typical_price.shift(1), 0)
    negative_flow = money_flow.where(typical_price < typical_price.shift(1), 0)
    positive_mf_sum = positive_flow.rolling(14).sum()
    negative_mf_sum = negative_flow.rolling(14).sum()
    mfi_ratio = _safe_divide(positive_mf_sum, negative_mf_sum, fill_value=1)
    df['mfi_14'] = 100 - (100 / (1 + mfi_ratio))

    # CMF - Chaikin Money Flow (-1 to 1, normalized)
    hl_range = (df['high'] - df['low']).replace(0, np.nan)
    clv = ((df['close'] - df['low']) - (df['high'] - df['close'])) / hl_range
    clv = clv.fillna(0)
    vol_sum = df['volume'].rolling(20).sum().replace(0, np.nan)
    df['cmf_20'] = (clv * df['volume']).rolling(20).sum() / vol_sum
    df['cmf_20'] = df['cmf_20'].fillna(0)

    # Ultimate Oscillator (0-100)
    bp = df['close'] - df[['low', 'close']].shift(1).min(axis=1)
    tr = df[['high', 'close']].shift(1).max(axis=1) - df[['low', 'close']].shift(1).min(axis=1)
    tr = tr.replace(0, np.nan)
    avg7 = bp.rolling(7).sum() / tr.rolling(7).sum()
    avg14 = bp.rolling(14).sum() / tr.rolling(14).sum()
    avg28 = bp.rolling(28).sum() / tr.rolling(28).sum()
    df['ultimate_osc'] = 100 * ((4 * avg7) + (2 * avg14) + avg28) / 7
    df['ultimate_osc'] = df['ultimate_osc'].replace([np.inf, -np.inf], np.nan)

    # ROC - Rate of Change (% normalized)
    for period in [5, 10, 20]:
        shifted = close.shift(period).replace(0, np.nan)
        df[f'roc_{period}'] = (close - close.shift(period)) / shifted * 100
        df[f'roc_{period}'] = df[f'roc_{period}'].clip(-50, 50)

    # ===========================================
    # 2. MOMENTUM INDICATORS (already normalized 0-100)
    # ===========================================

    # RSI (0-100)
    df['rsi_14'] = _calculate_rsi(close, 14)
    df['rsi_7'] = _calculate_rsi(close, 7)
    df['rsi_21'] = _calculate_rsi(close, 21)
    df['rsi_smooth'] = df['rsi_14'].rolling(3).mean()

    # Stochastic RSI (0-1)
    rsi_min = df['rsi_14'].rolling(14).min()
    rsi_max = df['rsi_14'].rolling(14).max()
    rsi_range = (rsi_max - rsi_min).replace(0, np.nan)
    df['stoch_rsi'] = (df['rsi_14'] - rsi_min) / rsi_range
    df['stoch_rsi_k'] = df['stoch_rsi'].rolling(3).mean()
    df['stoch_rsi_d'] = df['stoch_rsi_k'].rolling(3).mean()

    # CCI - Commodity Channel Index (normalized)
    tp = (df['high'] + df['low'] + df['close']) / 3
    tp_sma = tp.rolling(20).mean()
    tp_mad = tp.rolling(20).apply(lambda x: np.abs(x - x.mean()).mean(), raw=True)
    tp_mad = tp_mad.replace(0, np.nan)
    df['cci_20'] = (tp - tp_sma) / (0.015 * tp_mad)
    df['cci_20'] = df['cci_20'].clip(-500, 500)
    # Normalize CCI to 0-100
    df['cci_20_norm'] = (df['cci_20'] + 500) / 10  # -500,500 -> 0,100

    # TRIX (% normalized)
    ema1 = close.ewm(span=14).mean()
    ema2 = ema1.ewm(span=14).mean()
    ema3 = ema2.ewm(span=14).mean()
    df['trix'] = ema3.pct_change() * 100
    df['trix'] = df['trix'].clip(-10, 10)

    # KST - Know Sure Thing (normalized as %)
    roc1 = (close - close.shift(10)) / close.shift(10).replace(0, np.nan)
    roc2 = (close - close.shift(15)) / close.shift(15).replace(0, np.nan)
    roc3 = (close - close.shift(20)) / close.shift(20).replace(0, np.nan)
    roc4 = (close - close.shift(30)) / close.shift(30).replace(0, np.nan)
    df['kst'] = (roc1.rolling(10).mean() * 1 + roc2.rolling(10).mean() * 2 +
                 roc3.rolling(10).mean() * 3 + roc4.rolling(15).mean() * 4) * 100
    df['kst_signal'] = df['kst'].rolling(9).mean()
    df['kst_hist'] = df['kst'] - df['kst_signal']
    df['kst'] = df['kst'].clip(-50, 50)
    df['kst_signal'] = df['kst_signal'].clip(-50, 50)
    df['kst_hist'] = df['kst_hist'].clip(-20, 20)

    # ===========================================
    # 3. VOLUME INDICATORS (normalized as ratios)
    # ===========================================

    # OBV normalized as ratio vs SMA
    obv = (np.sign(close.diff()) * df['volume']).fillna(0).cumsum()
    df['obv_sma'] = obv.rolling(20).mean()
    df['obv_ratio'] = _safe_divide(obv, df['obv_sma'].replace(0, np.nan), fill_value=1)
    df['obv_ratio'] = df['obv_ratio'].clip(0.5, 2)

    # Force Index normalized by price and average volume
    force_raw = close.diff() * df['volume']
    vol_avg = df['volume'].rolling(20).mean().replace(0, np.nan)
    force_norm = force_raw / (close * vol_avg)
    df['force_index_13'] = force_norm.ewm(span=13).mean() * 100
    df['force_index_13'] = df['force_index_13'].clip(-10, 10)
    df['force_index_13_norm'] = df['force_index_13']  # Alias for model compatibility

    # EMV normalized
    dm = ((df['high'] + df['low']) / 2) - ((df['high'].shift(1) + df['low'].shift(1)) / 2)
    dm_pct = dm / close_safe * 100  # As percentage of price
    hl_range_pct = (df['high'] - df['low']) / close_safe * 100
    vol_ratio_emv = df['volume'] / vol_avg
    df['emv_norm'] = dm_pct / (vol_ratio_emv * hl_range_pct.replace(0, np.nan))
    df['emv_norm'] = df['emv_norm'].clip(-5, 5)
    df['emv_sma'] = df['emv_norm'].rolling(14).mean()

    # VW MACD normalized as % of price
    vol_price = close * df['volume']
    vol_12 = df['volume'].rolling(12).sum().replace(0, np.nan)
    vol_26 = df['volume'].rolling(26).sum().replace(0, np.nan)
    vwma_12 = vol_price.rolling(12).sum() / vol_12
    vwma_26 = vol_price.rolling(26).sum() / vol_26
    df['vw_macd_pct'] = (vwma_12 - vwma_26) / close_safe * 100
    df['vw_macd_pct'] = df['vw_macd_pct'].clip(-10, 10)

    # ===========================================
    # 4. MARKET STRUCTURE (normalized)
    # ===========================================

    # ATR as % of price
    high_low = df['high'] - df['low']
    high_close = (df['high'] - close.shift()).abs()
    low_close = (df['low'] - close.shift()).abs()
    true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    df['atr_14'] = true_range.rolling(14).mean()
    df['atr_14_pct'] = df['atr_14'] / close_safe * 100  # ATR as % of price

    # ADX and DI (already normalized 0-100)
    plus_dm = df['high'].diff()
    minus_dm = -df['low'].diff()
    plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0)
    minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0)
    tr_smooth = true_range.rolling(14).sum().replace(0, np.nan)
    plus_di = 100 * (plus_dm.rolling(14).sum() / tr_smooth)
    minus_di = 100 * (minus_dm.rolling(14).sum() / tr_smooth)
    df['plus_di'] = plus_di
    df['minus_di'] = minus_di
    di_sum = (plus_di + minus_di).replace(0, np.nan)
    dx = 100 * (plus_di - minus_di).abs() / di_sum
    df['adx'] = dx.rolling(14).mean()
    df['di_diff'] = plus_di - minus_di

    # Keltner Position (0-1)
    ema_20 = close.ewm(span=20).mean()
    df['keltner_upper'] = ema_20 + 2 * df['atr_14']
    df['keltner_lower'] = ema_20 - 2 * df['atr_14']
    keltner_range = (df['keltner_upper'] - df['keltner_lower']).replace(0, np.nan)
    df['keltner_position'] = (close - df['keltner_lower']) / keltner_range
    df['keltner_position'] = df['keltner_position'].clip(0, 1)

    # Donchian Position (0-1)
    for period in [10, 20, 55]:
        df[f'donchian_upper_{period}'] = df['high'].rolling(period).max()
        df[f'donchian_lower_{period}'] = df['low'].rolling(period).min()
        don_range = (df[f'donchian_upper_{period}'] - df[f'donchian_lower_{period}']).replace(0, np.nan)
        df[f'donchian_position_{period}'] = (close - df[f'donchian_lower_{period}']) / don_range
        df[f'donchian_position_{period}'] = df[f'donchian_position_{period}'].clip(0, 1)

    # Ichimoku normalized
    high_9 = df['high'].rolling(9).max()
    low_9 = df['low'].rolling(9).min()
    df['tenkan_sen'] = (high_9 + low_9) / 2
    high_26 = df['high'].rolling(26).max()
    low_26 = df['low'].rolling(26).min()
    df['kijun_sen'] = (high_26 + low_26) / 2
    df['ichimoku_diff_pct'] = (df['tenkan_sen'] - df['kijun_sen']) / close_safe * 100
    df['price_vs_kijun'] = (close - df['kijun_sen']) / close_safe * 100
    df['ichimoku_diff_pct'] = df['ichimoku_diff_pct'].clip(-10, 10)
    df['price_vs_kijun'] = df['price_vs_kijun'].clip(-20, 20)

    # ===========================================
    # 5. ML FEATURES (normalized)
    # ===========================================

    # Returns (%)
    for period in [1, 3, 5, 10, 20]:
        df[f'return_{period}'] = close.pct_change(period) * 100
        df[f'return_{period}'] = df[f'return_{period}'].clip(-50, 50)

    # Volatility as % (already normalized)
    df['volatility_10'] = close.pct_change().rolling(10).std() * 100
    df['volatility_20'] = close.pct_change().rolling(20).std() * 100
    df['volatility_10'] = df['volatility_10'].clip(0, 20)
    df['volatility_20'] = df['volatility_20'].clip(0, 20)

    # Skewness and Kurtosis (unitless)
    df['return_skew_20'] = close.pct_change().rolling(20).skew()
    df['return_kurt_20'] = close.pct_change().rolling(20).kurt()
    df['return_skew_20'] = df['return_skew_20'].clip(-5, 5)
    df['return_kurt_20'] = df['return_kurt_20'].clip(-5, 20)

    # Z-scores (unitless)
    std_20 = close.rolling(20).std().replace(0, np.nan)
    std_50 = close.rolling(50).std().replace(0, np.nan)
    df['price_zscore_20'] = (close - close.rolling(20).mean()) / std_20
    df['price_zscore_50'] = (close - close.rolling(50).mean()) / std_50
    df['price_zscore_20'] = df['price_zscore_20'].clip(-4, 4)
    df['price_zscore_50'] = df['price_zscore_50'].clip(-4, 4)

    # Distance to max/min as %
    df['dist_high_20_pct'] = (close - df['high'].rolling(20).max()) / close_safe * 100
    df['dist_low_20_pct'] = (close - df['low'].rolling(20).min()) / close_safe * 100

    # Counters (normalized)
    is_green = close > df['open']
    df['consecutive_green'] = is_green.groupby((~is_green).cumsum()).cumcount()
    df.loc[~is_green, 'consecutive_green'] = 0
    df['consecutive_green'] = df['consecutive_green'].clip(0, 20)

    is_red = close < df['open']
    df['consecutive_red'] = is_red.groupby((~is_red).cumsum()).cumcount()
    df.loc[~is_red, 'consecutive_red'] = 0
    df['consecutive_red'] = df['consecutive_red'].clip(0, 20)

    # Volume as ratio (unitless)
    vol_sma = df['volume'].rolling(20).mean().replace(0, np.nan)
    df['vol_momentum'] = df['volume'] / vol_sma
    df['vol_momentum'] = df['vol_momentum'].clip(0, 5)
    df['vol_change_pct'] = df['volume'].pct_change(5) * 100
    df['vol_change_pct'] = df['vol_change_pct'].clip(-100, 200)

    # Bars since local max/min (confirmed with 1-bar delay to avoid look-ahead bias)
    # We detect if the PREVIOUS bar was a local max/min (confirmed by current bar)
    local_max = (df['high'].shift(1) > df['high'].shift(2)) & (df['high'].shift(1) > df['high'])
    df['bars_since_local_max'] = local_max.groupby((~local_max).cumsum()).cumcount()
    df['bars_since_local_max'] = df['bars_since_local_max'].clip(0, 100)

    local_min = (df['low'].shift(1) < df['low'].shift(2)) & (df['low'].shift(1) < df['low'])
    df['bars_since_local_min'] = local_min.groupby((~local_min).cumsum()).cumcount()
    df['bars_since_local_min'] = df['bars_since_local_min'].clip(0, 100)

    # ===========================================
    # 6. BOLLINGER BANDS (normalized)
    # ===========================================

    df['sma_20'] = close.rolling(20).mean()
    df['std_20'] = close.rolling(20).std()
    df['bb_upper'] = df['sma_20'] + 2 * df['std_20']
    df['bb_lower'] = df['sma_20'] - 2 * df['std_20']
    bb_range = (df['bb_upper'] - df['bb_lower']).replace(0, np.nan)
    df['bb_position'] = (close - df['bb_lower']) / bb_range
    df['bb_position'] = df['bb_position'].clip(-0.5, 1.5)

    # Distance to BB in ATRs (normalized)
    atr_safe = df['atr_14'].replace(0, np.nan)
    df['dist_to_lower_bb'] = (close - df['bb_lower']) / atr_safe
    df['dist_to_lower_bb'] = df['dist_to_lower_bb'].clip(-10, 10)
    df['dist_to_upper_bb_atr'] = (df['bb_upper'] - close) / atr_safe
    df['dist_to_upper_bb_atr'] = df['dist_to_upper_bb_atr'].clip(-10, 10)

    # BB Width as % of price
    df['bb_width_pct'] = (df['bb_upper'] - df['bb_lower']) / close_safe * 100
    df['bb_width_pct'] = df['bb_width_pct'].clip(0, 30)

    # ===========================================
    # 7. MOVING AVERAGES (as % distance)
    # ===========================================

    df['sma_10'] = close.rolling(10).mean()
    df['sma_50'] = close.rolling(50).mean()

    df['dist_sma_10_pct'] = (close - df['sma_10']) / close_safe * 100
    df['dist_sma_20_pct'] = (close - df['sma_20']) / close_safe * 100
    df['dist_sma_50_pct'] = (close - df['sma_50']) / close_safe * 100

    df['dist_sma_10_pct'] = df['dist_sma_10_pct'].clip(-20, 20)
    df['dist_sma_20_pct'] = df['dist_sma_20_pct'].clip(-20, 20)
    df['dist_sma_50_pct'] = df['dist_sma_50_pct'].clip(-30, 30)

    # SMA slopes as %
    df['sma_10_slope'] = df['sma_10'].pct_change(5) * 100
    df['sma_20_slope'] = df['sma_20'].pct_change(5) * 100
    df['sma_10_slope'] = df['sma_10_slope'].clip(-10, 10)
    df['sma_20_slope'] = df['sma_20_slope'].clip(-10, 10)

    # ===========================================
    # 8. DRAWDOWN AND RUNUP (%)
    # ===========================================

    df['rolling_max_20'] = close.rolling(20).max()
    df['rolling_min_20'] = close.rolling(20).min()

    df['drawdown_pct'] = (close - df['rolling_max_20']) / df['rolling_max_20'].replace(0, np.nan) * 100
    df['runup_pct'] = (close - df['rolling_min_20']) / df['rolling_min_20'].replace(0, np.nan) * 100

    df['drawdown_pct'] = df['drawdown_pct'].clip(-50, 0)
    df['runup_pct'] = df['runup_pct'].clip(0, 100)

    # ===========================================
    # 9. MACD (normalized as % of price)
    # ===========================================

    df['ema_12'] = close.ewm(span=12).mean()
    df['ema_26'] = close.ewm(span=26).mean()
    df['macd'] = df['ema_12'] - df['ema_26']
    df['macd_signal'] = df['macd'].ewm(span=9).mean()
    df['macd_hist'] = df['macd'] - df['macd_signal']

    # Normalize MACD as % of price
    df['macd_pct'] = df['macd'] / close_safe * 100
    df['macd_signal_pct'] = df['macd_signal'] / close_safe * 100
    df['macd_hist_pct'] = df['macd_hist'] / close_safe * 100

    df['macd_pct'] = df['macd_pct'].clip(-5, 5)
    df['macd_signal_pct'] = df['macd_signal_pct'].clip(-5, 5)
    df['macd_hist_pct'] = df['macd_hist_pct'].clip(-3, 3)

    # ===========================================
    # 10. STOCHASTIC (already normalized 0-100)
    # ===========================================

    lowest_low = df['low'].rolling(14).min()
    highest_high = df['high'].rolling(14).max()
    stoch_range = (highest_high - lowest_low).replace(0, np.nan)
    df['stoch_k'] = 100 * (close - lowest_low) / stoch_range
    df['stoch_d'] = df['stoch_k'].rolling(3).mean()

    df['williams_r'] = -100 * (df['high'].rolling(14).max() - close) / stoch_range

    # ===========================================
    # 11. PRICE MOMENTUM (normalized)
    # ===========================================

    df['price_slope_3'] = (close - close.shift(3)) / close.shift(3).replace(0, np.nan) * 100
    df['price_slope_5_pct'] = (close - close.shift(5)) / close.shift(5).replace(0, np.nan) * 100
    df['price_acceleration'] = df['price_slope_3'] - df['price_slope_3'].shift(3)

    df['price_slope_3'] = df['price_slope_3'].clip(-20, 20)
    df['price_slope_5_pct'] = df['price_slope_5_pct'].clip(-20, 20)
    df['price_acceleration'] = df['price_acceleration'].clip(-10, 10)

    # ===========================================
    # 12. RANGE POSITION (0-1)
    # ===========================================

    for n in [10, 20, 50]:
        min_n = df['low'].rolling(n).min()
        max_n = df['high'].rolling(n).max()
        range_n = (max_n - min_n).replace(0, np.nan)
        df[f'range_position_{n}'] = (close - min_n) / range_n
        df[f'range_position_{n}'] = df[f'range_position_{n}'].clip(0, 1)

        df[f'dist_to_min_{n}'] = (close - min_n) / close_safe * 100
        df[f'dist_to_max_{n}_pct'] = (max_n - close) / close_safe * 100
        df[f'dist_to_min_{n}'] = df[f'dist_to_min_{n}'].clip(0, 50)
        df[f'dist_to_max_{n}_pct'] = df[f'dist_to_max_{n}_pct'].clip(0, 50)

    # ===========================================
    # 13. VOLUME RATIO (unitless)
    # ===========================================

    df['vol_sma_20'] = df['volume'].rolling(20).mean()
    df['vol_ratio'] = df['volume'] / df['vol_sma_20'].replace(0, np.nan)
    df['vol_ratio'] = df['vol_ratio'].clip(0, 5)

    # ===========================================
    # 14. CANDLESTICK PATTERNS (% of price)
    # ===========================================

    df['body_size_pct'] = abs(close - df['open']) / close_safe * 100
    df['lower_shadow_pct'] = (df[['open', 'close']].min(axis=1) - df['low']) / close_safe * 100
    df['upper_shadow_pct'] = (df['high'] - df[['open', 'close']].max(axis=1)) / close_safe * 100

    df['body_size_pct'] = df['body_size_pct'].clip(0, 10)
    df['lower_shadow_pct'] = df['lower_shadow_pct'].clip(0, 10)
    df['upper_shadow_pct'] = df['upper_shadow_pct'].clip(0, 10)

    # ===========================================
    # 15. RSI DIVERGENCE (normalized)
    # ===========================================

    lookback_div = 10
    df['price_max_10'] = close.rolling(lookback_div).max()
    df['rsi_max_10'] = df['rsi_7'].rolling(lookback_div).max()

    df['price_vs_recent_max_pct'] = (df['price_max_10'] - close) / close_safe * 100
    df['rsi_vs_recent_max'] = df['rsi_max_10'] - df['rsi_7']
    df['rsi_divergence_bearish'] = df['price_vs_recent_max_pct'] - df['rsi_vs_recent_max'] / 10

    df['price_min_10'] = close.rolling(lookback_div).min()
    df['rsi_min_10'] = df['rsi_7'].rolling(lookback_div).min()

    df['price_vs_recent_min'] = (close - df['price_min_10']) / close_safe * 100
    df['rsi_vs_recent_min'] = df['rsi_7'] - df['rsi_min_10']
    df['rsi_divergence_bullish'] = df['rsi_vs_recent_min'] / 10 - df['price_vs_recent_min']

    df['rsi_divergence_bearish'] = df['rsi_divergence_bearish'].clip(-20, 20)
    df['rsi_divergence_bullish'] = df['rsi_divergence_bullish'].clip(-20, 20)

    # ===========================================
    # 16. ATR RATIO (unitless)
    # ===========================================

    df['atr_sma_50'] = df['atr_14'].rolling(50).mean()
    df['atr_ratio'] = df['atr_14'] / df['atr_sma_50'].replace(0, np.nan)
    df['atr_ratio'] = df['atr_ratio'].clip(0.5, 3)

    # ===========================================
    # 17. TIME FEATURES (cyclical, -1 to 1)
    # ===========================================

    if 'timestamp' in df.columns:
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df['hour'] = df['timestamp'].dt.hour
        df['day_of_week'] = df['timestamp'].dt.dayofweek
        df['hour_sin'] = np.sin(2 * np.pi * df['hour'] / 24)
        df['hour_cos'] = np.cos(2 * np.pi * df['hour'] / 24)
        df['dow_sin'] = np.sin(2 * np.pi * df['day_of_week'] / 7)
        df['dow_cos'] = np.cos(2 * np.pi * df['day_of_week'] / 7)

    # ===========================================
    # FINAL CLEANUP
    # ===========================================

    # Replace infinities and NaN
    df = df.replace([np.inf, -np.inf], np.nan)

    return df


# Feature lists used by the trained models
# These must match exactly the feature names used during model training
FINAL_FEATURES_MIN: List[str] = [
    'drawdown_pct', 'dist_sma_10_pct', 'cci_20', 'price_vs_kijun',
    'force_index_13_norm', 'return_10', 'volatility_10', 'stoch_d',
    'macd_hist_pct', 'rsi_min_10', 'rsi_smooth', 'rsi_7',
    'price_zscore_50', 'macd_pct', 'price_slope_3'
]

FINAL_FEATURES_MAX: List[str] = [
    'runup_pct', 'price_vs_recent_min', 'dist_to_min_50', 'dist_sma_20_pct',
    'stoch_d', 'rsi_min_10', 'cci_20', 'return_5', 'rsi_max_10',
    'volatility_10', 'rsi_smooth', 'force_index_13_norm', 'dist_to_lower_bb',
    'macd_hist_pct', 'price_zscore_50'
]
