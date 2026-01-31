"""
Optimización de umbrales de filtros.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional, Callable
from itertools import product
from .simulator import simulate_filter, FilterResult


def grid_search_thresholds(
    df: pd.DataFrame,
    feature_col: str,
    threshold_range: Tuple[float, float],
    n_steps: int = 20,
    operator: str = '>',
    target_col: str = 'is_winner',
    pnl_col: str = 'pnl',
    min_trades_pct: float = 10.0
) -> pd.DataFrame:
    """
    Búsqueda de grid para encontrar mejor umbral de un filtro.

    Args:
        df: DataFrame con trades y features
        feature_col: Columna de feature
        threshold_range: (min, max) del rango a buscar
        n_steps: Número de pasos en el grid
        operator: '>', '<', '>=', '<='
        target_col: Columna target
        pnl_col: Columna de PnL
        min_trades_pct: Porcentaje mínimo de trades

    Returns:
        DataFrame con resultados por umbral
    """
    thresholds = np.linspace(threshold_range[0], threshold_range[1], n_steps)
    min_trades = int(len(df) * min_trades_pct / 100)

    results = []

    for thresh in thresholds:
        # Crear condición
        if operator == '>':
            condition = df[feature_col] > thresh
        elif operator == '>=':
            condition = df[feature_col] >= thresh
        elif operator == '<':
            condition = df[feature_col] < thresh
        elif operator == '<=':
            condition = df[feature_col] <= thresh
        else:
            raise ValueError(f"Operador no válido: {operator}")

        name = f"{feature_col} {operator} {thresh:.4f}"

        try:
            result = simulate_filter(df, name, condition, target_col, pnl_col, verbose=False)

            if result.trades_after >= min_trades:
                results.append({
                    'threshold': thresh,
                    'trades_after': result.trades_after,
                    'filter_pct': result.filter_pct,
                    'win_rate_after': result.win_rate_after,
                    'win_rate_change': result.win_rate_change,
                    'pnl_after': result.pnl_after,
                    'pnl_change': result.pnl_change,
                    'avg_pnl_after': result.avg_pnl_after,
                })
        except Exception:
            continue

    return pd.DataFrame(results)


def optimize_filter_params(
    df: pd.DataFrame,
    filter_func: Callable[[pd.DataFrame, dict], pd.Series],
    param_grid: Dict[str, List],
    target_col: str = 'is_winner',
    pnl_col: str = 'pnl',
    objective: str = 'win_rate_change',
    min_trades_pct: float = 10.0
) -> Tuple[dict, pd.DataFrame]:
    """
    Optimiza parámetros de un filtro complejo.

    Args:
        df: DataFrame con trades y features
        filter_func: Función(df, params) -> Series booleana
        param_grid: Diccionario {param: [valores]}
        target_col: Columna target
        pnl_col: Columna de PnL
        objective: Métrica a optimizar
        min_trades_pct: Porcentaje mínimo de trades

    Returns:
        Tuple (mejores_params, df_resultados)

    Example:
        >>> def my_filter(df, params):
        ...     return (df['rsi_14'] > params['rsi_thresh']) & \
        ...            (df['return_skewness_20'] > params['skew_thresh'])
        >>>
        >>> best, results = optimize_filter_params(
        ...     df, my_filter,
        ...     {'rsi_thresh': [25, 30, 35], 'skew_thresh': [-1, -0.5, 0]}
        ... )
    """
    param_names = list(param_grid.keys())
    param_values = list(param_grid.values())

    min_trades = int(len(df) * min_trades_pct / 100)
    results = []

    # Generar todas las combinaciones
    for values in product(*param_values):
        params = dict(zip(param_names, values))

        try:
            condition = filter_func(df, params)
            name = ', '.join([f"{k}={v}" for k, v in params.items()])

            result = simulate_filter(df, name, condition, target_col, pnl_col, verbose=False)

            if result.trades_after >= min_trades:
                row = {
                    **params,
                    'trades_after': result.trades_after,
                    'filter_pct': result.filter_pct,
                    'win_rate_after': result.win_rate_after,
                    'win_rate_change': result.win_rate_change,
                    'pnl_after': result.pnl_after,
                    'pnl_change': result.pnl_change,
                    'avg_pnl_after': result.avg_pnl_after,
                }
                results.append(row)

        except Exception:
            continue

    df_results = pd.DataFrame(results)

    if df_results.empty:
        return {}, df_results

    # Ordenar por objetivo
    df_results = df_results.sort_values(objective, ascending=False)
    df_results = df_results.reset_index(drop=True)

    # Extraer mejores params
    best_row = df_results.iloc[0]
    best_params = {name: best_row[name] for name in param_names}

    return best_params, df_results


def plot_threshold_heatmap(
    df_results: pd.DataFrame,
    x_col: str,
    y_col: str,
    value_col: str = 'win_rate_change',
    figsize: Tuple[int, int] = (10, 8),
    cmap: str = 'RdYlGn'
) -> None:
    """
    Grafica heatmap de resultados de optimización.

    Args:
        df_results: DataFrame con resultados de grid search
        x_col: Columna para eje X
        y_col: Columna para eje Y
        value_col: Columna de valores a mostrar
        figsize: Tamaño de figura
        cmap: Colormap
    """
    import matplotlib.pyplot as plt

    # Crear pivot table
    pivot = df_results.pivot_table(
        index=y_col,
        columns=x_col,
        values=value_col,
        aggfunc='mean'
    )

    fig, ax = plt.subplots(figsize=figsize)

    im = ax.imshow(pivot.values, cmap=cmap, aspect='auto')

    # Labels
    ax.set_xticks(range(len(pivot.columns)))
    ax.set_xticklabels([f'{v:.2f}' for v in pivot.columns], rotation=45)
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels([f'{v:.2f}' for v in pivot.index])

    ax.set_xlabel(x_col)
    ax.set_ylabel(y_col)
    ax.set_title(f'{value_col} by {x_col} and {y_col}')

    # Colorbar
    plt.colorbar(im, ax=ax, label=value_col)

    # Valores en celdas
    for i in range(len(pivot.index)):
        for j in range(len(pivot.columns)):
            val = pivot.values[i, j]
            if not np.isnan(val):
                color = 'white' if abs(val) > (pivot.values.max() - pivot.values.min()) / 2 else 'black'
                ax.text(j, i, f'{val:.1f}', ha='center', va='center', color=color, fontsize=8)

    plt.tight_layout()
    plt.show()


def find_robust_threshold(
    df: pd.DataFrame,
    feature_col: str,
    threshold_range: Tuple[float, float],
    operator: str = '>',
    n_bootstraps: int = 100,
    sample_pct: float = 0.8,
    target_col: str = 'is_winner'
) -> dict:
    """
    Encuentra umbral robusto usando bootstrap.

    Args:
        df: DataFrame con trades
        feature_col: Columna de feature
        threshold_range: Rango de búsqueda
        operator: Operador de comparación
        n_bootstraps: Número de muestras bootstrap
        sample_pct: Porcentaje de muestra
        target_col: Columna target

    Returns:
        Dict con umbral óptimo y estadísticas
    """
    thresholds = np.linspace(threshold_range[0], threshold_range[1], 20)
    sample_size = int(len(df) * sample_pct)

    # Almacenar mejores umbrales de cada bootstrap
    best_thresholds = []

    for _ in range(n_bootstraps):
        # Muestra aleatoria
        sample = df.sample(n=sample_size, replace=True)

        # Evaluar cada umbral
        best_thresh = None
        best_wr_change = -np.inf

        for thresh in thresholds:
            if operator == '>':
                mask = sample[feature_col] > thresh
            else:
                mask = sample[feature_col] < thresh

            if mask.sum() < 10:
                continue

            wr_before = sample[target_col].mean()
            wr_after = sample.loc[mask, target_col].mean()
            wr_change = wr_after - wr_before

            if wr_change > best_wr_change:
                best_wr_change = wr_change
                best_thresh = thresh

        if best_thresh is not None:
            best_thresholds.append(best_thresh)

    if not best_thresholds:
        return {'threshold': None, 'confidence': 0}

    best_thresholds = np.array(best_thresholds)

    return {
        'threshold': np.median(best_thresholds),
        'mean': np.mean(best_thresholds),
        'std': np.std(best_thresholds),
        'confidence_interval': (np.percentile(best_thresholds, 5), np.percentile(best_thresholds, 95)),
        'stability': 1 - (np.std(best_thresholds) / (threshold_range[1] - threshold_range[0]))
    }
