"""
Funciones para cargar datos OHLCV y trades desde archivos CSV.
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Optional, Union


def load_candles(
    filepath: Union[str, Path],
    datetime_col: str = 'timestamp',
    parse_dates: bool = True,
    chunk_size: Optional[int] = None
) -> pd.DataFrame:
    """
    Carga datos OHLCV desde un archivo CSV.

    Args:
        filepath: Ruta al archivo CSV
        datetime_col: Nombre de la columna de fecha/hora
        parse_dates: Si parsear la columna de fecha como datetime
        chunk_size: Tamaño de chunks para archivos grandes (None = cargar todo)

    Returns:
        DataFrame con columnas: timestamp, open, high, low, close, volume
        y el índice como datetime si parse_dates=True

    Raises:
        FileNotFoundError: Si el archivo no existe
        ValueError: Si faltan columnas requeridas
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"Archivo no encontrado: {filepath}")

    # Tipos de datos optimizados para memoria
    dtypes = {
        'open': np.float64,
        'high': np.float64,
        'low': np.float64,
        'close': np.float64,
        'volume': np.float64,
    }

    if chunk_size:
        # Lectura por chunks para archivos muy grandes
        chunks = []
        for chunk in pd.read_csv(
            filepath,
            dtype=dtypes,
            parse_dates=[datetime_col] if parse_dates else False,
            chunksize=chunk_size
        ):
            chunks.append(chunk)
        df = pd.concat(chunks, ignore_index=True)
    else:
        df = pd.read_csv(
            filepath,
            dtype=dtypes,
            parse_dates=[datetime_col] if parse_dates else False
        )

    # Normalizar nombres de columnas a minúsculas
    df.columns = df.columns.str.lower()

    # Verificar columnas requeridas
    required_cols = {'open', 'high', 'low', 'close', 'volume'}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Columnas faltantes: {missing}")

    # Establecer índice datetime
    datetime_col_lower = datetime_col.lower()
    if datetime_col_lower in df.columns:
        df.set_index(datetime_col_lower, inplace=True)
        df.index.name = 'timestamp'
    elif 'date' in df.columns:
        df.set_index('date', inplace=True)
        df.index.name = 'timestamp'

    # Ordenar por fecha
    df.sort_index(inplace=True)

    # Eliminar duplicados
    df = df[~df.index.duplicated(keep='first')]

    return df


def load_trades(
    filepath: Union[str, Path],
    datetime_cols: Optional[list] = None
) -> pd.DataFrame:
    """
    Carga datos de trades desde un archivo CSV.

    Args:
        filepath: Ruta al archivo CSV
        datetime_cols: Columnas a parsear como datetime (auto-detecta si None)

    Returns:
        DataFrame con los trades y columnas datetime parseadas

    Raises:
        FileNotFoundError: Si el archivo no existe
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"Archivo no encontrado: {filepath}")

    # Columnas típicas de datetime en archivos de trades
    if datetime_cols is None:
        datetime_cols = ['entry_time', 'exit_time', 'timestamp', 'date']

    df = pd.read_csv(filepath)

    # Normalizar nombres de columnas
    df.columns = df.columns.str.lower()

    # Parsear columnas de fecha encontradas
    for col in datetime_cols:
        col_lower = col.lower()
        if col_lower in df.columns:
            df[col_lower] = pd.to_datetime(df[col_lower], errors='coerce')

    # Calcular columnas derivadas si no existen
    if 'pnl' not in df.columns and 'profit' in df.columns:
        df['pnl'] = df['profit']

    if 'is_winner' not in df.columns and 'pnl' in df.columns:
        df['is_winner'] = (df['pnl'] > 0).astype(int)

    return df


def validate_data(
    df_candles: pd.DataFrame,
    df_trades: pd.DataFrame,
    tolerance_minutes: int = 15
) -> dict:
    """
    Valida compatibilidad entre datos de velas y trades.

    Args:
        df_candles: DataFrame de velas OHLCV
        df_trades: DataFrame de trades
        tolerance_minutes: Tolerancia en minutos para matching de tiempos

    Returns:
        dict con resultados de validación:
        - valid: bool indicando si los datos son compatibles
        - candles_range: tuple (start, end) del rango de velas
        - trades_range: tuple (start, end) del rango de trades
        - trades_in_range: número de trades dentro del rango de velas
        - trades_outside: número de trades fuera del rango
        - warnings: lista de advertencias
    """
    result = {
        'valid': True,
        'candles_range': (df_candles.index.min(), df_candles.index.max()),
        'trades_range': None,
        'trades_in_range': 0,
        'trades_outside': 0,
        'warnings': []
    }

    # Determinar columna de tiempo de entrada en trades
    entry_col = None
    for col in ['entry_time', 'timestamp', 'date']:
        if col in df_trades.columns:
            entry_col = col
            break

    if entry_col is None:
        result['valid'] = False
        result['warnings'].append("No se encontró columna de tiempo en trades")
        return result

    # Rango de trades
    trades_start = df_trades[entry_col].min()
    trades_end = df_trades[entry_col].max()
    result['trades_range'] = (trades_start, trades_end)

    # Contar trades dentro/fuera del rango
    candles_start = df_candles.index.min()
    candles_end = df_candles.index.max()

    tolerance = pd.Timedelta(minutes=tolerance_minutes)
    in_range = (
        (df_trades[entry_col] >= candles_start - tolerance) &
        (df_trades[entry_col] <= candles_end + tolerance)
    )

    result['trades_in_range'] = in_range.sum()
    result['trades_outside'] = (~in_range).sum()

    # Advertencias
    if result['trades_outside'] > 0:
        result['warnings'].append(
            f"{result['trades_outside']} trades están fuera del rango de velas"
        )

    if trades_start < candles_start:
        result['warnings'].append(
            f"Trades comienzan antes que las velas: {trades_start} < {candles_start}"
        )

    if trades_end > candles_end:
        result['warnings'].append(
            f"Trades terminan después que las velas: {trades_end} > {candles_end}"
        )

    # Verificar gaps en las velas
    expected_freq = pd.infer_freq(df_candles.index[:100])
    if expected_freq:
        expected_count = len(pd.date_range(candles_start, candles_end, freq=expected_freq))
        actual_count = len(df_candles)
        gap_pct = (expected_count - actual_count) / expected_count * 100
        if gap_pct > 1:
            result['warnings'].append(
                f"Posibles gaps en velas: {gap_pct:.1f}% de velas faltantes"
            )

    return result
