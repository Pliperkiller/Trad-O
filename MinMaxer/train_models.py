#!/usr/bin/env python3
"""
Script para entrenar y guardar los modelos de detección de mínimos y máximos.
"""

import sys
sys.path.insert(0, '.')

from minmaxer import ExtremesDetector, StrategyType
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
import joblib
import warnings
warnings.filterwarnings('ignore')

# ============================================================
# CONFIGURACIÓN
# ============================================================

N_CANDLES = -100000  # Últimas 100k velas
DATA_FILE = 'downloads/BTCUSDT_15m_2020-01-01_2026-01-19.csv'

# Features finales para cada modelo (seleccionadas por análisis de importancia)
FINAL_FEATURES_MIN = [
    'drawdown_pct', 'dist_sma_10_pct', 'cci_20', 'price_vs_kijun',
    'force_index_13', 'return_10', 'volatility_10', 'stoch_d',
    'macd_hist', 'rsi_min_10', 'rsi_smooth', 'rsi_7',
    'price_zscore_50', 'macd', 'price_slope_3'
]

FINAL_FEATURES_MAX = [
    'runup_pct', 'price_vs_recent_min', 'dist_to_min_50', 'dist_sma_20_pct',
    'stoch_d', 'rsi_min_10', 'cci_20', 'return_5', 'rsi_max_10',
    'volatility_10', 'rsi_smooth', 'force_index_13', 'dist_to_lower_bb',
    'macd_hist', 'price_zscore_50'
]

# ============================================================
# FUNCIÓN DE FEATURES
# ============================================================

def safe_divide(a, b, fill_value=0):
    """División segura que evita infinitos"""
    result = a / b
    result = result.replace([np.inf, -np.inf], fill_value)
    return result

def add_all_features(df):
    """Agregar todas las features al dataframe"""
    df = df.copy()

    def calculate_rsi(series, period=14):
        delta = series.diff()
        gain = delta.where(delta > 0, 0).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = safe_divide(gain, loss, fill_value=0)
        return 100 - (100 / (1 + rs))

    close = df['close']
    close_safe = close.replace(0, np.nan)

    # MFI
    typical_price = (df['high'] + df['low'] + df['close']) / 3
    money_flow = typical_price * df['volume']
    positive_flow = money_flow.where(typical_price > typical_price.shift(1), 0)
    negative_flow = money_flow.where(typical_price < typical_price.shift(1), 0)
    positive_mf_sum = positive_flow.rolling(14).sum()
    negative_mf_sum = negative_flow.rolling(14).sum()
    mfi_ratio = safe_divide(positive_mf_sum, negative_mf_sum, fill_value=1)
    df['mfi_14'] = 100 - (100 / (1 + mfi_ratio))

    # CMF
    hl_range = (df['high'] - df['low']).replace(0, np.nan)
    clv = ((df['close'] - df['low']) - (df['high'] - df['close'])) / hl_range
    clv = clv.fillna(0)
    vol_sum = df['volume'].rolling(20).sum().replace(0, np.nan)
    df['cmf_20'] = (clv * df['volume']).rolling(20).sum() / vol_sum
    df['cmf_20'] = df['cmf_20'].fillna(0)

    # Ultimate Oscillator
    bp = df['close'] - df[['low', 'close']].shift(1).min(axis=1)
    tr = df[['high', 'close']].shift(1).max(axis=1) - df[['low', 'close']].shift(1).min(axis=1)
    tr = tr.replace(0, np.nan)
    avg7 = bp.rolling(7).sum() / tr.rolling(7).sum()
    avg14 = bp.rolling(14).sum() / tr.rolling(14).sum()
    avg28 = bp.rolling(28).sum() / tr.rolling(28).sum()
    df['ultimate_osc'] = 100 * ((4 * avg7) + (2 * avg14) + avg28) / 7

    # ROC
    for period in [5, 10, 20]:
        shifted = close.shift(period).replace(0, np.nan)
        df[f'roc_{period}'] = (close - close.shift(period)) / shifted * 100

    # RSI
    df['rsi_14'] = calculate_rsi(close, 14)
    df['rsi_7'] = calculate_rsi(close, 7)
    df['rsi_21'] = calculate_rsi(close, 21)
    df['rsi_smooth'] = df['rsi_14'].rolling(3).mean()

    # Stochastic RSI
    rsi_min = df['rsi_14'].rolling(14).min()
    rsi_max = df['rsi_14'].rolling(14).max()
    rsi_range = (rsi_max - rsi_min).replace(0, np.nan)
    df['stoch_rsi'] = (df['rsi_14'] - rsi_min) / rsi_range
    df['stoch_rsi_k'] = df['stoch_rsi'].rolling(3).mean()
    df['stoch_rsi_d'] = df['stoch_rsi_k'].rolling(3).mean()

    # CCI
    tp = (df['high'] + df['low'] + df['close']) / 3
    tp_sma = tp.rolling(20).mean()
    tp_mad = tp.rolling(20).apply(lambda x: np.abs(x - x.mean()).mean())
    tp_mad = tp_mad.replace(0, np.nan)
    df['cci_20'] = (tp - tp_sma) / (0.015 * tp_mad)
    df['cci_20'] = df['cci_20'].clip(-500, 500)

    # TRIX
    ema1 = close.ewm(span=14).mean()
    ema2 = ema1.ewm(span=14).mean()
    ema3 = ema2.ewm(span=14).mean()
    df['trix'] = ema3.pct_change() * 100
    df['trix'] = df['trix'].clip(-10, 10)

    # KST
    roc1 = (close - close.shift(10)) / close.shift(10).replace(0, np.nan)
    roc2 = (close - close.shift(15)) / close.shift(15).replace(0, np.nan)
    roc3 = (close - close.shift(20)) / close.shift(20).replace(0, np.nan)
    roc4 = (close - close.shift(30)) / close.shift(30).replace(0, np.nan)
    df['kst'] = (roc1.rolling(10).mean() * 1 + roc2.rolling(10).mean() * 2 +
                 roc3.rolling(10).mean() * 3 + roc4.rolling(15).mean() * 4) * 100
    df['kst_signal'] = df['kst'].rolling(9).mean()
    df['kst_hist'] = df['kst'] - df['kst_signal']

    # OBV
    obv = (np.sign(close.diff()) * df['volume']).fillna(0).cumsum()
    df['obv'] = obv
    df['obv_sma'] = obv.rolling(20).mean()
    df['obv_ratio'] = safe_divide(obv, df['obv_sma'], fill_value=1)
    df['obv_ratio'] = df['obv_ratio'].clip(-10, 10)

    # Force Index
    df['force_index'] = close.diff() * df['volume']
    df['force_index_13'] = df['force_index'].ewm(span=13).mean()

    # EMV
    dm = ((df['high'] + df['low']) / 2) - ((df['high'].shift(1) + df['low'].shift(1)) / 2)
    hl_range = (df['high'] - df['low']).replace(0, np.nan)
    br = (df['volume'] / 1e8) / hl_range
    br = br.replace(0, np.nan)
    df['emv'] = dm / br
    df['emv'] = df['emv'].clip(-1000, 1000)
    df['emv_sma'] = df['emv'].rolling(14).mean()

    # VW MACD
    vol_price = close * df['volume']
    vol_12 = df['volume'].rolling(12).sum().replace(0, np.nan)
    vol_26 = df['volume'].rolling(26).sum().replace(0, np.nan)
    vwma_12 = vol_price.rolling(12).sum() / vol_12
    vwma_26 = vol_price.rolling(26).sum() / vol_26
    df['vw_macd'] = vwma_12 - vwma_26

    # ATR
    high_low = df['high'] - df['low']
    high_close = (df['high'] - close.shift()).abs()
    low_close = (df['low'] - close.shift()).abs()
    true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    df['atr_14'] = true_range.rolling(14).mean()

    # ADX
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

    # Keltner
    ema_20 = close.ewm(span=20).mean()
    df['keltner_upper'] = ema_20 + 2 * df['atr_14']
    df['keltner_lower'] = ema_20 - 2 * df['atr_14']
    keltner_range = (df['keltner_upper'] - df['keltner_lower']).replace(0, np.nan)
    df['keltner_position'] = (close - df['keltner_lower']) / keltner_range

    # Donchian
    for period in [10, 20, 55]:
        df[f'donchian_upper_{period}'] = df['high'].rolling(period).max()
        df[f'donchian_lower_{period}'] = df['low'].rolling(period).min()
        don_range = (df[f'donchian_upper_{period}'] - df[f'donchian_lower_{period}']).replace(0, np.nan)
        df[f'donchian_position_{period}'] = (close - df[f'donchian_lower_{period}']) / don_range

    # Ichimoku
    high_9 = df['high'].rolling(9).max()
    low_9 = df['low'].rolling(9).min()
    df['tenkan_sen'] = (high_9 + low_9) / 2
    high_26 = df['high'].rolling(26).max()
    low_26 = df['low'].rolling(26).min()
    df['kijun_sen'] = (high_26 + low_26) / 2
    df['ichimoku_diff'] = df['tenkan_sen'] - df['kijun_sen']
    kijun_safe = df['kijun_sen'].replace(0, np.nan)
    df['price_vs_kijun'] = (close - df['kijun_sen']) / kijun_safe * 100

    # Returns
    for period in [1, 3, 5, 10, 20]:
        df[f'return_{period}'] = close.pct_change(period) * 100
        df[f'return_{period}'] = df[f'return_{period}'].clip(-50, 50)

    # Volatilidad
    df['volatility_10'] = close.pct_change().rolling(10).std() * 100
    df['volatility_20'] = close.pct_change().rolling(20).std() * 100

    # Skewness y Kurtosis
    df['return_skew_20'] = close.pct_change().rolling(20).skew()
    df['return_kurt_20'] = close.pct_change().rolling(20).kurt()
    df['return_skew_20'] = df['return_skew_20'].clip(-10, 10)
    df['return_kurt_20'] = df['return_kurt_20'].clip(-10, 50)

    # Z-scores
    std_20 = close.rolling(20).std().replace(0, np.nan)
    std_50 = close.rolling(50).std().replace(0, np.nan)
    df['price_zscore_20'] = (close - close.rolling(20).mean()) / std_20
    df['price_zscore_50'] = (close - close.rolling(50).mean()) / std_50
    df['price_zscore_20'] = df['price_zscore_20'].clip(-5, 5)
    df['price_zscore_50'] = df['price_zscore_50'].clip(-5, 5)

    # Distancias
    df['dist_high_20'] = (close - df['high'].rolling(20).max()) / close_safe * 100
    df['dist_low_20'] = (close - df['low'].rolling(20).min()) / close_safe * 100

    # Velas consecutivas
    is_green = close > df['open']
    df['consecutive_green'] = is_green.groupby((~is_green).cumsum()).cumcount()
    df.loc[~is_green, 'consecutive_green'] = 0

    is_red = close < df['open']
    df['consecutive_red'] = is_red.groupby((~is_red).cumsum()).cumcount()
    df.loc[~is_red, 'consecutive_red'] = 0

    # Volumen momentum
    vol_sma = df['volume'].rolling(20).mean().replace(0, np.nan)
    df['vol_momentum'] = df['volume'] / vol_sma
    df['vol_momentum'] = df['vol_momentum'].clip(0, 10)
    df['vol_change'] = df['volume'].pct_change(5) * 100
    df['vol_change'] = df['vol_change'].clip(-200, 500)

    # Bars since local min/max (CORREGIDO: sin look-ahead bias en features)
    local_max = (df['high'].shift(1) > df['high'].shift(2)) & (df['high'].shift(1) > df['high'])
    df['bars_since_local_max'] = local_max.groupby((~local_max).cumsum()).cumcount()

    local_min = (df['low'].shift(1) < df['low'].shift(2)) & (df['low'].shift(1) < df['low'])
    df['bars_since_local_min'] = local_min.groupby((~local_min).cumsum()).cumcount()

    # Bollinger
    df['sma_20'] = close.rolling(20).mean()
    df['std_20'] = close.rolling(20).std()
    df['bb_upper'] = df['sma_20'] + 2 * df['std_20']
    df['bb_lower'] = df['sma_20'] - 2 * df['std_20']
    bb_range = (df['bb_upper'] - df['bb_lower']).replace(0, np.nan)
    df['bb_position'] = (close - df['bb_lower']) / bb_range
    atr_safe = df['atr_14'].replace(0, np.nan)
    df['dist_to_lower_bb'] = (close - df['bb_lower']) / atr_safe
    df['dist_to_lower_bb'] = df['dist_to_lower_bb'].clip(-20, 20)
    df['dist_to_upper_bb'] = (df['bb_upper'] - close) / atr_safe
    df['dist_to_upper_bb'] = df['dist_to_upper_bb'].clip(-20, 20)

    # SMAs
    df['sma_10'] = close.rolling(10).mean()
    sma10_safe = df['sma_10'].replace(0, np.nan)
    sma20_safe = df['sma_20'].replace(0, np.nan)
    df['dist_sma_10_pct'] = (close - df['sma_10']) / sma10_safe * 100
    df['dist_sma_20_pct'] = (close - df['sma_20']) / sma20_safe * 100

    # Drawdown y Runup
    df['rolling_max_20'] = close.rolling(20).max()
    df['rolling_min_20'] = close.rolling(20).min()
    max_safe = df['rolling_max_20'].replace(0, np.nan)
    min_safe = df['rolling_min_20'].replace(0, np.nan)
    df['drawdown_pct'] = (close - df['rolling_max_20']) / max_safe * 100
    df['runup_pct'] = (close - df['rolling_min_20']) / min_safe * 100

    # MACD
    df['ema_12'] = close.ewm(span=12).mean()
    df['ema_26'] = close.ewm(span=26).mean()
    df['macd'] = df['ema_12'] - df['ema_26']
    df['macd_signal'] = df['macd'].ewm(span=9).mean()
    df['macd_hist'] = df['macd'] - df['macd_signal']

    # Stochastic
    lowest_low = df['low'].rolling(14).min()
    highest_high = df['high'].rolling(14).max()
    stoch_range = (highest_high - lowest_low).replace(0, np.nan)
    df['stoch_k'] = 100 * (close - lowest_low) / stoch_range
    df['stoch_d'] = df['stoch_k'].rolling(3).mean()

    # Williams %R
    df['williams_r'] = -100 * (df['high'].rolling(14).max() - close) / stoch_range

    # Slopes
    close_3 = close.shift(3).replace(0, np.nan)
    close_5 = close.shift(5).replace(0, np.nan)
    df['price_slope_3'] = (close - close.shift(3)) / close_3 * 100
    df['price_slope_5'] = (close - close.shift(5)) / close_5 * 100
    df['price_acceleration'] = df['price_slope_3'] - df['price_slope_3'].shift(3)

    # Range positions
    for n in [10, 20, 50]:
        min_n = df['low'].rolling(n).min()
        max_n = df['high'].rolling(n).max()
        range_n = (max_n - min_n).replace(0, np.nan)
        df[f'range_position_{n}'] = (close - min_n) / range_n
        min_safe_n = min_n.replace(0, np.nan)
        max_safe_n = max_n.replace(0, np.nan)
        df[f'dist_to_min_{n}'] = (close - min_n) / min_safe_n * 100
        df[f'dist_to_max_{n}'] = (max_n - close) / max_safe_n * 100

    # Volumen
    df['vol_sma_20'] = df['volume'].rolling(20).mean()
    vol_sma_safe = df['vol_sma_20'].replace(0, np.nan)
    df['vol_ratio'] = df['volume'] / vol_sma_safe
    df['vol_ratio'] = df['vol_ratio'].clip(0, 10)

    # Patrones de velas
    df['body_size'] = abs(close - df['open'])
    df['lower_shadow'] = df[['open', 'close']].min(axis=1) - df['low']
    df['lower_shadow_pct'] = df['lower_shadow'] / close_safe * 100
    df['upper_shadow'] = df['high'] - df[['open', 'close']].max(axis=1)
    df['upper_shadow_pct'] = df['upper_shadow'] / close_safe * 100

    # RSI Divergence
    lookback_div = 10
    df['price_max_10'] = close.rolling(lookback_div).max()
    df['rsi_max_10'] = df['rsi_7'].rolling(lookback_div).max()
    price_max_safe = df['price_max_10'].replace(0, np.nan)
    df['price_vs_recent_max'] = (df['price_max_10'] - close) / price_max_safe * 100
    df['rsi_vs_recent_max'] = df['rsi_max_10'] - df['rsi_7']

    df['price_min_10'] = close.rolling(lookback_div).min()
    df['rsi_min_10'] = df['rsi_7'].rolling(lookback_div).min()
    price_min_safe = df['price_min_10'].replace(0, np.nan)
    df['price_vs_recent_min'] = (close - df['price_min_10']) / price_min_safe * 100
    df['rsi_vs_recent_min'] = df['rsi_7'] - df['rsi_min_10']
    df['rsi_divergence'] = df['rsi_vs_recent_min'] - df['price_vs_recent_min']

    # ATR ratio
    df['atr_sma_50'] = df['atr_14'].rolling(50).mean()
    atr_sma_safe = df['atr_sma_50'].replace(0, np.nan)
    df['atr_ratio'] = df['atr_14'] / atr_sma_safe

    # Tiempo
    if 'timestamp' in df.columns:
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df['hour'] = df['timestamp'].dt.hour
        df['day_of_week'] = df['timestamp'].dt.dayofweek
        df['hour_sin'] = np.sin(2 * np.pi * df['hour'] / 24)
        df['hour_cos'] = np.cos(2 * np.pi * df['hour'] / 24)
        df['dow_sin'] = np.sin(2 * np.pi * df['day_of_week'] / 7)
        df['dow_cos'] = np.cos(2 * np.pi * df['day_of_week'] / 7)

    return df


def main():
    print("="*70)
    print("ENTRENAMIENTO DE MODELOS MIN/MAX")
    print("="*70)

    # Cargar datos
    print(f"\n1. Cargando datos desde {DATA_FILE}...")
    df = pd.read_csv(DATA_FILE)[N_CANDLES:]
    print(f"   Total velas: {len(df):,}")

    # Detectar extremos
    print("\n2. Detectando extremos con zigzag...")
    detector = ExtremesDetector(
        strategy_type=StrategyType.TREND_FOLLOWING,
        zigzag_threshold=0.01
    )
    df_extremes = detector.detect(df, column="close")

    stats = detector.get_statistics(df_extremes)
    print(f"   Mínimos detectados: {stats['minima_count']}")
    print(f"   Máximos detectados: {stats['maxima_count']}")

    # Preparar targets
    df_model = df_extremes.copy()
    df_model['is_minimo'] = (df_model['signal'] == -1).astype(int)
    df_model['is_maximo'] = (df_model['signal'] == 1).astype(int)

    # Agregar features
    print("\n3. Agregando features...")
    df_model = add_all_features(df_model)

    # Target con ventana centrada (sin look-ahead bias en labels)
    WINDOW_AROUND = 2
    df_model['target_min'] = (
        df_model['is_minimo']
        .rolling(window=2*WINDOW_AROUND + 1, center=True)
        .max()
    )
    df_model['target_max'] = (
        df_model['is_maximo']
        .rolling(window=2*WINDOW_AROUND + 1, center=True)
        .max()
    )

    # Limpiar NaN e infinitos
    print("\n4. Limpiando datos...")
    df_model = df_model.replace([np.inf, -np.inf], np.nan)
    rows_before = len(df_model)
    df_model = df_model.dropna()
    rows_after = len(df_model)
    print(f"   Filas eliminadas: {rows_before - rows_after:,}")
    print(f"   Filas finales: {len(df_model):,}")

    # Split temporal 80/20
    split_idx = int(len(df_model) * 0.8)
    df_train = df_model.iloc[:split_idx].copy()
    df_test = df_model.iloc[split_idx:].copy()

    print(f"\n5. Split temporal:")
    print(f"   Train: {len(df_train):,} velas ({len(df_train)/len(df_model)*100:.1f}%)")
    print(f"   Test: {len(df_test):,} velas ({len(df_test)/len(df_model)*100:.1f}%)")

    # ============================================================
    # ENTRENAR MODELO DE MÍNIMOS
    # ============================================================

    print("\n" + "="*70)
    print("ENTRENANDO MODELO DE MÍNIMOS")
    print("="*70)

    X_train_min = df_train[FINAL_FEATURES_MIN].replace([np.inf, -np.inf], np.nan).fillna(0)
    X_test_min = df_test[FINAL_FEATURES_MIN].replace([np.inf, -np.inf], np.nan).fillna(0)
    y_train_min = df_train['target_min']
    y_test_min = df_test['target_min']

    model_min = RandomForestClassifier(
        n_estimators=100,
        max_depth=10,
        min_samples_leaf=20,
        class_weight='balanced',
        random_state=42,
        n_jobs=-1
    )

    print("   Entrenando...")
    model_min.fit(X_train_min, y_train_min)

    # Evaluar
    scores_min = model_min.predict_proba(X_test_min)[:, 1]
    auc_min = roc_auc_score(y_test_min, scores_min)
    print(f"   AUC-ROC: {auc_min:.4f}")

    # ============================================================
    # ENTRENAR MODELO DE MÁXIMOS
    # ============================================================

    print("\n" + "="*70)
    print("ENTRENANDO MODELO DE MÁXIMOS")
    print("="*70)

    X_train_max = df_train[FINAL_FEATURES_MAX].replace([np.inf, -np.inf], np.nan).fillna(0)
    X_test_max = df_test[FINAL_FEATURES_MAX].replace([np.inf, -np.inf], np.nan).fillna(0)
    y_train_max = df_train['target_max']
    y_test_max = df_test['target_max']

    model_max = RandomForestClassifier(
        n_estimators=100,
        max_depth=10,
        min_samples_leaf=20,
        class_weight='balanced',
        random_state=42,
        n_jobs=-1
    )

    print("   Entrenando...")
    model_max.fit(X_train_max, y_train_max)

    # Evaluar
    scores_max = model_max.predict_proba(X_test_max)[:, 1]
    auc_max = roc_auc_score(y_test_max, scores_max)
    print(f"   AUC-ROC: {auc_max:.4f}")

    # ============================================================
    # GUARDAR MODELOS
    # ============================================================

    print("\n" + "="*70)
    print("GUARDANDO MODELOS")
    print("="*70)

    joblib.dump(model_min, 'model_min_normalized.joblib')
    print("   ✓ model_min_normalized.joblib")

    joblib.dump(model_max, 'model_max_normalized.joblib')
    print("   ✓ model_max_normalized.joblib")

    # Guardar configuración
    config = {
        'features_min': FINAL_FEATURES_MIN,
        'features_max': FINAL_FEATURES_MAX,
        'window_around': WINDOW_AROUND,
        'n_candles': N_CANDLES,
        'auc_min': auc_min,
        'auc_max': auc_max,
    }
    joblib.dump(config, 'model_config.joblib')
    print("   ✓ model_config.joblib")

    print("\n" + "="*70)
    print("RESUMEN")
    print("="*70)
    print(f"   Modelo Mínimos: AUC = {auc_min:.4f}")
    print(f"   Modelo Máximos: AUC = {auc_max:.4f}")
    print("\n✅ Modelos entrenados y guardados exitosamente!")


if __name__ == "__main__":
    main()
