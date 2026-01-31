"""
Utilidades para visualización de grandes datasets.
"""

import pandas as pd
import numpy as np
from typing import Optional, Tuple


def smart_sample(
    df: pd.DataFrame,
    max_points: int = 50000,
    preserve_extremes: bool = True,
    value_col: Optional[str] = None
) -> pd.DataFrame:
    """
    Muestrea inteligentemente un DataFrame preservando patrones.

    Útil para visualización de datasets grandes donde graficar
    millones de puntos sería ineficiente.

    Args:
        df: DataFrame a muestrear
        max_points: Número máximo de puntos
        preserve_extremes: Si preservar puntos extremos (máximos, mínimos)
        value_col: Columna de valor para detectar extremos

    Returns:
        DataFrame muestreado
    """
    if len(df) <= max_points:
        return df

    if preserve_extremes and value_col and value_col in df.columns:
        # Reservar espacio para extremos
        extreme_budget = int(max_points * 0.1)
        regular_budget = max_points - extreme_budget

        # Identificar puntos extremos
        values = df[value_col]
        rolling_max = values.rolling(window=20, center=True).max()
        rolling_min = values.rolling(window=20, center=True).min()

        is_local_max = (values == rolling_max) & (values != values.shift(1))
        is_local_min = (values == rolling_min) & (values != values.shift(1))
        is_extreme = is_local_max | is_local_min

        extreme_points = df[is_extreme].head(extreme_budget)

        # Muestrear el resto uniformemente
        regular_indices = df.index[~is_extreme]
        if len(regular_indices) > regular_budget:
            step = len(regular_indices) // regular_budget
            sampled_indices = regular_indices[::step][:regular_budget]
            regular_points = df.loc[sampled_indices]
        else:
            regular_points = df.loc[regular_indices]

        # Combinar y ordenar
        result = pd.concat([extreme_points, regular_points])
        result = result.sort_index()

        return result

    else:
        # Muestreo uniforme simple
        step = len(df) // max_points
        return df.iloc[::step].head(max_points)


def aggregate_data(
    df: pd.DataFrame,
    period: str = 'D',
    agg_dict: Optional[dict] = None
) -> pd.DataFrame:
    """
    Agrega datos a un período mayor para visualización.

    Args:
        df: DataFrame con índice datetime
        period: Período de agregación ('D', 'W', 'M', 'H')
        agg_dict: Diccionario de agregación {col: func}

    Returns:
        DataFrame agregado
    """
    if not isinstance(df.index, pd.DatetimeIndex):
        if 'timestamp' in df.columns:
            df = df.set_index('timestamp')
        else:
            raise ValueError("DataFrame debe tener índice datetime")

    if agg_dict is None:
        # Agregación por defecto para OHLCV
        agg_dict = {
            'open': 'first',
            'high': 'max',
            'low': 'min',
            'close': 'last',
            'volume': 'sum'
        }
        # Filtrar solo columnas existentes
        agg_dict = {k: v for k, v in agg_dict.items() if k in df.columns}

    return df.resample(period).agg(agg_dict).dropna()


def downsample_for_plotting(
    x: np.ndarray,
    y: np.ndarray,
    max_points: int = 10000,
    method: str = 'lttb'
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Reduce puntos para plotting usando algoritmo LTTB.

    Largest Triangle Three Buckets (LTTB) es un algoritmo de downsampling
    que preserva la forma visual de la serie.

    Args:
        x: Array de valores X
        y: Array de valores Y
        max_points: Número máximo de puntos
        method: 'lttb', 'uniform', 'min_max'

    Returns:
        Tuple (x_downsampled, y_downsampled)
    """
    if len(x) <= max_points:
        return x, y

    if method == 'uniform':
        step = len(x) // max_points
        indices = np.arange(0, len(x), step)[:max_points]
        return x[indices], y[indices]

    elif method == 'min_max':
        # Preserva mínimos y máximos por bucket
        bucket_size = len(x) // (max_points // 2)
        indices = []

        for i in range(0, len(x), bucket_size):
            bucket = y[i:i + bucket_size]
            if len(bucket) > 0:
                indices.append(i + np.argmin(bucket))
                indices.append(i + np.argmax(bucket))

        indices = sorted(set(indices))[:max_points]
        return x[indices], y[indices]

    elif method == 'lttb':
        # Implementación simplificada de LTTB
        bucket_size = (len(x) - 2) // (max_points - 2)

        indices = [0]  # Primer punto

        for i in range(max_points - 2):
            # Bucket actual
            start = 1 + i * bucket_size
            end = min(start + bucket_size, len(x) - 1)

            # Punto promedio del siguiente bucket
            next_start = end
            next_end = min(next_start + bucket_size, len(x))
            avg_x = np.mean(x[next_start:next_end]) if next_end > next_start else x[-1]
            avg_y = np.mean(y[next_start:next_end]) if next_end > next_start else y[-1]

            # Punto anterior
            prev_x = x[indices[-1]]
            prev_y = y[indices[-1]]

            # Encontrar punto que maximiza el área del triángulo
            max_area = -1
            best_idx = start

            for j in range(start, end):
                # Área del triángulo
                area = abs(
                    (prev_x - avg_x) * (y[j] - prev_y) -
                    (prev_x - x[j]) * (avg_y - prev_y)
                ) * 0.5

                if area > max_area:
                    max_area = area
                    best_idx = j

            indices.append(best_idx)

        indices.append(len(x) - 1)  # Último punto

        return x[indices], y[indices]

    else:
        raise ValueError(f"Método desconocido: {method}")


def auto_bin_count(n_samples: int) -> int:
    """
    Calcula número óptimo de bins para histograma.

    Args:
        n_samples: Número de muestras

    Returns:
        Número recomendado de bins
    """
    # Regla de Freedman-Diaconis simplificada
    if n_samples < 50:
        return 10
    elif n_samples < 200:
        return 20
    elif n_samples < 1000:
        return 30
    elif n_samples < 10000:
        return 50
    else:
        return int(np.sqrt(n_samples))


def detect_outliers(
    series: pd.Series,
    method: str = 'iqr',
    threshold: float = 1.5
) -> pd.Series:
    """
    Detecta outliers en una serie.

    Args:
        series: Serie de datos
        method: 'iqr', 'zscore', 'mad'
        threshold: Umbral para detección

    Returns:
        Serie booleana (True = outlier)
    """
    if method == 'iqr':
        q1 = series.quantile(0.25)
        q3 = series.quantile(0.75)
        iqr = q3 - q1
        lower = q1 - threshold * iqr
        upper = q3 + threshold * iqr
        return (series < lower) | (series > upper)

    elif method == 'zscore':
        z_scores = (series - series.mean()) / series.std()
        return np.abs(z_scores) > threshold

    elif method == 'mad':
        median = series.median()
        mad = (series - median).abs().median()
        modified_z = 0.6745 * (series - median) / mad
        return np.abs(modified_z) > threshold

    else:
        raise ValueError(f"Método desconocido: {method}")
