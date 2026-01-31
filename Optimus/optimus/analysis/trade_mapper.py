"""
Mapeo de trades a features de velas.
"""

import pandas as pd
import numpy as np
from typing import Optional, List, Union


def map_trades_to_features(
    df_trades: pd.DataFrame,
    df_candles: pd.DataFrame,
    entry_col: str = 'entry_time',
    tolerance: str = '1min'
) -> pd.DataFrame:
    """
    Mapea cada trade a las features de la vela de entrada.

    Args:
        df_trades: DataFrame de trades con columna de tiempo de entrada
        df_candles: DataFrame de velas con features calculadas
        entry_col: Nombre de la columna de tiempo de entrada
        tolerance: Tolerancia para matching de timestamps

    Returns:
        DataFrame con trades y sus features de entrada correspondientes
    """
    # Validar inputs
    if entry_col not in df_trades.columns:
        raise ValueError(f"Columna '{entry_col}' no encontrada en trades")

    # Asegurar que entry_col es datetime
    if not pd.api.types.is_datetime64_any_dtype(df_trades[entry_col]):
        df_trades = df_trades.copy()
        df_trades[entry_col] = pd.to_datetime(df_trades[entry_col])

    # Asegurar que el índice de candles es datetime
    if not isinstance(df_candles.index, pd.DatetimeIndex):
        df_candles = df_candles.copy()
        if 'timestamp' in df_candles.columns:
            df_candles.set_index('timestamp', inplace=True)

    # Crear copia para no modificar original
    result = df_trades.copy()

    # Columnas de features (excluir OHLCV base)
    base_cols = {'open', 'high', 'low', 'close', 'volume'}
    feature_cols = [col for col in df_candles.columns if col not in base_cols]

    # Inicializar columnas de features
    for col in feature_cols:
        result[col] = np.nan

    # Mapear cada trade
    tolerance_td = pd.Timedelta(tolerance)

    for idx, trade in df_trades.iterrows():
        entry_time = trade[entry_col]

        # Buscar vela más cercana
        candle_idx = df_candles.index.get_indexer([entry_time], method='nearest')[0]

        if candle_idx >= 0 and candle_idx < len(df_candles):
            candle_time = df_candles.index[candle_idx]

            # Verificar que está dentro de tolerancia
            if abs(candle_time - entry_time) <= tolerance_td:
                for col in feature_cols:
                    result.loc[idx, col] = df_candles.iloc[candle_idx][col]

    # Reportar matching
    matched = result[feature_cols[0]].notna().sum() if feature_cols else 0
    total = len(result)
    match_pct = (matched / total) * 100 if total > 0 else 0

    print(f"Trades mapeados: {matched}/{total} ({match_pct:.1f}%)")

    return result


def get_entry_features(
    entry_time: Union[str, pd.Timestamp],
    df_candles: pd.DataFrame,
    feature_cols: Optional[List[str]] = None
) -> pd.Series:
    """
    Obtiene las features de una vela específica.

    Args:
        entry_time: Timestamp de la entrada
        df_candles: DataFrame de velas con features
        feature_cols: Columnas de features a retornar (None = todas)

    Returns:
        Series con las features de esa vela
    """
    if isinstance(entry_time, str):
        entry_time = pd.Timestamp(entry_time)

    # Asegurar índice datetime
    if not isinstance(df_candles.index, pd.DatetimeIndex):
        if 'timestamp' in df_candles.columns:
            df_candles = df_candles.set_index('timestamp')
        else:
            raise ValueError("DataFrame debe tener índice datetime o columna 'timestamp'")

    # Buscar vela más cercana
    idx = df_candles.index.get_indexer([entry_time], method='nearest')[0]

    if idx < 0 or idx >= len(df_candles):
        raise ValueError(f"No se encontró vela para {entry_time}")

    candle = df_candles.iloc[idx]

    if feature_cols is not None:
        return candle[feature_cols]

    # Excluir columnas base
    base_cols = {'open', 'high', 'low', 'close', 'volume'}
    feature_cols = [col for col in candle.index if col not in base_cols]

    return candle[feature_cols]


def create_analysis_dataset(
    df_trades: pd.DataFrame,
    df_candles: pd.DataFrame,
    target_col: str = 'is_winner',
    pnl_col: str = 'pnl',
    entry_col: str = 'entry_time'
) -> pd.DataFrame:
    """
    Crea dataset de análisis completo con target y features.

    Args:
        df_trades: DataFrame de trades
        df_candles: DataFrame de velas con features
        target_col: Columna target binaria (se crea si no existe)
        pnl_col: Columna de PnL para crear target
        entry_col: Columna de tiempo de entrada

    Returns:
        DataFrame listo para análisis con:
        - target: variable objetivo (is_winner)
        - pnl: profit/loss del trade
        - features: indicadores al momento de entrada
    """
    # Mapear features
    df_analysis = map_trades_to_features(df_trades, df_candles, entry_col)

    # Crear target si no existe
    if target_col not in df_analysis.columns:
        if pnl_col in df_analysis.columns:
            df_analysis[target_col] = (df_analysis[pnl_col] > 0).astype(int)
        else:
            raise ValueError(f"No se puede crear target: no existe '{pnl_col}' ni '{target_col}'")

    # Eliminar filas sin features
    base_cols = {'open', 'high', 'low', 'close', 'volume'}
    feature_cols = [col for col in df_candles.columns if col not in base_cols]

    if feature_cols:
        initial_count = len(df_analysis)
        df_analysis = df_analysis.dropna(subset=[feature_cols[0]])
        dropped = initial_count - len(df_analysis)
        if dropped > 0:
            print(f"Eliminados {dropped} trades sin features")

    return df_analysis
