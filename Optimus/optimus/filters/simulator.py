"""
Simulador de filtros de trading.
"""

import pandas as pd
import numpy as np
from dataclasses import dataclass
from typing import Callable, Optional, Union


@dataclass
class FilterResult:
    """Resultado de simulación de filtro."""
    name: str
    trades_before: int
    trades_after: int
    trades_filtered: int
    filter_pct: float

    win_rate_before: float
    win_rate_after: float
    win_rate_change: float

    pnl_before: float
    pnl_after: float
    pnl_change: float
    pnl_change_pct: float

    avg_pnl_before: float
    avg_pnl_after: float

    condition_str: str

    def __repr__(self):
        return (
            f"FilterResult('{self.name}')\n"
            f"  Trades: {self.trades_before} → {self.trades_after} "
            f"(-{self.trades_filtered}, -{self.filter_pct:.1f}%)\n"
            f"  Win Rate: {self.win_rate_before:.1f}% → {self.win_rate_after:.1f}% "
            f"({self.win_rate_change:+.1f}%)\n"
            f"  Total PnL: {self.pnl_before:.2f} → {self.pnl_after:.2f} "
            f"({self.pnl_change:+.2f}, {self.pnl_change_pct:+.1f}%)\n"
            f"  Avg PnL: {self.avg_pnl_before:.4f} → {self.avg_pnl_after:.4f}"
        )


def simulate_filter(
    df: pd.DataFrame,
    name: str,
    condition: Union[pd.Series, Callable[[pd.DataFrame], pd.Series]],
    target_col: str = 'is_winner',
    pnl_col: str = 'pnl',
    verbose: bool = True
) -> FilterResult:
    """
    Simula el efecto de aplicar un filtro a los trades.

    Args:
        df: DataFrame con trades y features
        name: Nombre descriptivo del filtro
        condition: Condición booleana (Series) o función que genera la condición
            - Si es Series: df[condition] selecciona trades que pasan el filtro
            - Si es función: condition(df) retorna Series booleana
        target_col: Columna target (binaria)
        pnl_col: Columna de PnL
        verbose: Mostrar resultado

    Returns:
        FilterResult con métricas antes/después

    Example:
        >>> # Filtro simple
        >>> result = simulate_filter(df, "RSI > 30", df['rsi_14'] > 30)

        >>> # Filtro con función
        >>> result = simulate_filter(
        ...     df, "RSI and Skew",
        ...     lambda d: (d['rsi_14'] > 30) & (d['return_skewness_20'] > -0.5)
        ... )
    """
    # Evaluar condición
    if callable(condition):
        mask = condition(df)
    else:
        mask = condition

    # Asegurar que es Series booleana
    if not isinstance(mask, pd.Series):
        mask = pd.Series(mask, index=df.index)

    # Alinear índices
    mask = mask.reindex(df.index).fillna(False).astype(bool)

    # Calcular métricas antes
    trades_before = len(df)
    win_rate_before = df[target_col].mean() * 100 if target_col in df.columns else 0
    pnl_before = df[pnl_col].sum() if pnl_col in df.columns else 0
    avg_pnl_before = df[pnl_col].mean() if pnl_col in df.columns else 0

    # Aplicar filtro
    df_filtered = df[mask]

    # Calcular métricas después
    trades_after = len(df_filtered)
    trades_filtered = trades_before - trades_after
    filter_pct = (trades_filtered / trades_before * 100) if trades_before > 0 else 0

    if trades_after > 0:
        win_rate_after = df_filtered[target_col].mean() * 100 if target_col in df.columns else 0
        pnl_after = df_filtered[pnl_col].sum() if pnl_col in df.columns else 0
        avg_pnl_after = df_filtered[pnl_col].mean() if pnl_col in df.columns else 0
    else:
        win_rate_after = 0
        pnl_after = 0
        avg_pnl_after = 0

    # Calcular cambios
    win_rate_change = win_rate_after - win_rate_before
    pnl_change = pnl_after - pnl_before
    pnl_change_pct = (pnl_change / abs(pnl_before) * 100) if pnl_before != 0 else 0

    # Crear resultado
    result = FilterResult(
        name=name,
        trades_before=trades_before,
        trades_after=trades_after,
        trades_filtered=trades_filtered,
        filter_pct=filter_pct,
        win_rate_before=win_rate_before,
        win_rate_after=win_rate_after,
        win_rate_change=win_rate_change,
        pnl_before=pnl_before,
        pnl_after=pnl_after,
        pnl_change=pnl_change,
        pnl_change_pct=pnl_change_pct,
        avg_pnl_before=avg_pnl_before,
        avg_pnl_after=avg_pnl_after,
        condition_str=name
    )

    if verbose:
        print(result)

    return result


def quick_filter_scan(
    df: pd.DataFrame,
    filters: dict,
    target_col: str = 'is_winner',
    pnl_col: str = 'pnl',
    sort_by: str = 'win_rate_change'
) -> pd.DataFrame:
    """
    Evalúa múltiples filtros y retorna resumen ordenado.

    Args:
        df: DataFrame con trades y features
        filters: Diccionario {nombre: condición}
        target_col: Columna target
        pnl_col: Columna de PnL
        sort_by: Columna para ordenar resultados

    Returns:
        DataFrame con resultados de todos los filtros
    """
    results = []

    for name, condition in filters.items():
        try:
            result = simulate_filter(df, name, condition, target_col, pnl_col, verbose=False)
            results.append({
                'name': name,
                'trades_after': result.trades_after,
                'filter_pct': result.filter_pct,
                'win_rate_after': result.win_rate_after,
                'win_rate_change': result.win_rate_change,
                'pnl_after': result.pnl_after,
                'pnl_change': result.pnl_change,
                'avg_pnl_after': result.avg_pnl_after,
            })
        except Exception as e:
            continue

    df_results = pd.DataFrame(results)

    if len(df_results) > 0 and sort_by in df_results.columns:
        df_results = df_results.sort_values(sort_by, ascending=False)

    return df_results.reset_index(drop=True)


def filter_effectiveness_score(result: FilterResult, weights: Optional[dict] = None) -> float:
    """
    Calcula score de efectividad de un filtro.

    Args:
        result: FilterResult
        weights: Pesos para cada métrica

    Returns:
        Score de efectividad
    """
    if weights is None:
        weights = {
            'win_rate_change': 0.4,
            'pnl_change_pct': 0.3,
            'trades_kept': 0.3,
        }

    trades_kept_pct = 100 - result.filter_pct

    score = (
        weights['win_rate_change'] * result.win_rate_change +
        weights['pnl_change_pct'] * max(result.pnl_change_pct, -50) / 10 +
        weights['trades_kept'] * (trades_kept_pct - 50) / 10
    )

    return score
