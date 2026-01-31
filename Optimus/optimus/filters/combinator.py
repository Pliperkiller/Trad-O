"""
Combinador de filtros para encontrar mejores combinaciones.
"""

import pandas as pd
import numpy as np
from itertools import combinations
from typing import Dict, List, Callable, Optional, Union
from .simulator import simulate_filter, FilterResult


def evaluate_filter_combination(
    df: pd.DataFrame,
    filters: Dict[str, Union[pd.Series, Callable]],
    operator: str = 'AND',
    target_col: str = 'is_winner',
    pnl_col: str = 'pnl',
    verbose: bool = False
) -> FilterResult:
    """
    Evalúa una combinación de filtros.

    Args:
        df: DataFrame con trades y features
        filters: Diccionario {nombre: condición}
        operator: 'AND' (todos) o 'OR' (cualquiera)
        target_col: Columna target
        pnl_col: Columna de PnL
        verbose: Mostrar resultado

    Returns:
        FilterResult de la combinación
    """
    # Evaluar cada condición
    conditions = []
    filter_names = []

    for name, condition in filters.items():
        if callable(condition):
            mask = condition(df)
        else:
            mask = condition

        if not isinstance(mask, pd.Series):
            mask = pd.Series(mask, index=df.index)

        conditions.append(mask.reindex(df.index).fillna(False).astype(bool))
        filter_names.append(name)

    # Combinar condiciones
    if operator.upper() == 'AND':
        combined = conditions[0]
        for cond in conditions[1:]:
            combined = combined & cond
        name = ' AND '.join(filter_names)
    else:
        combined = conditions[0]
        for cond in conditions[1:]:
            combined = combined | cond
        name = ' OR '.join(filter_names)

    return simulate_filter(df, name, combined, target_col, pnl_col, verbose)


def generate_filter_combinations(
    df: pd.DataFrame,
    filters: Dict[str, Union[pd.Series, Callable]],
    max_filters: int = 3,
    operator: str = 'AND',
    target_col: str = 'is_winner',
    pnl_col: str = 'pnl',
    min_trades_pct: float = 10.0,
    sort_by: str = 'win_rate_change'
) -> pd.DataFrame:
    """
    Genera y evalúa todas las combinaciones de filtros.

    Args:
        df: DataFrame con trades y features
        filters: Diccionario {nombre: condición}
        max_filters: Número máximo de filtros por combinación
        operator: 'AND' o 'OR'
        target_col: Columna target
        pnl_col: Columna de PnL
        min_trades_pct: Porcentaje mínimo de trades que deben pasar
        sort_by: Columna para ordenar

    Returns:
        DataFrame con resultados ordenados
    """
    filter_names = list(filters.keys())
    results = []

    total_trades = len(df)
    min_trades = int(total_trades * min_trades_pct / 100)

    # Generar combinaciones de 1 a max_filters
    for n in range(1, max_filters + 1):
        for combo in combinations(filter_names, n):
            combo_filters = {name: filters[name] for name in combo}

            try:
                result = evaluate_filter_combination(
                    df, combo_filters, operator, target_col, pnl_col, verbose=False
                )

                # Filtrar por mínimo de trades
                if result.trades_after < min_trades:
                    continue

                results.append({
                    'combination': ' & '.join(combo) if operator == 'AND' else ' | '.join(combo),
                    'n_filters': n,
                    'trades_after': result.trades_after,
                    'filter_pct': result.filter_pct,
                    'win_rate_before': result.win_rate_before,
                    'win_rate_after': result.win_rate_after,
                    'win_rate_change': result.win_rate_change,
                    'pnl_before': result.pnl_before,
                    'pnl_after': result.pnl_after,
                    'pnl_change': result.pnl_change,
                    'pnl_change_pct': result.pnl_change_pct,
                    'avg_pnl_after': result.avg_pnl_after,
                })

            except Exception:
                continue

    df_results = pd.DataFrame(results)

    if len(df_results) > 0 and sort_by in df_results.columns:
        df_results = df_results.sort_values(sort_by, ascending=False)

    return df_results.reset_index(drop=True)


def find_best_filter_set(
    df: pd.DataFrame,
    filters: Dict[str, Union[pd.Series, Callable]],
    objective: str = 'win_rate_change',
    max_filters: int = 3,
    min_trades_pct: float = 20.0
) -> Optional[Dict]:
    """
    Encuentra el mejor conjunto de filtros según objetivo.

    Args:
        df: DataFrame con trades y features
        filters: Diccionario de filtros
        objective: Métrica a optimizar
        max_filters: Máximo de filtros a combinar
        min_trades_pct: Porcentaje mínimo de trades

    Returns:
        Dict con mejor combinación o None si no hay mejoras
    """
    df_combos = generate_filter_combinations(
        df, filters, max_filters, 'AND',
        min_trades_pct=min_trades_pct,
        sort_by=objective
    )

    if df_combos.empty:
        return None

    best = df_combos.iloc[0]

    return {
        'filters': best['combination'].split(' & '),
        'win_rate_change': best['win_rate_change'],
        'pnl_change': best['pnl_change'],
        'trades_kept_pct': 100 - best['filter_pct'],
        'metrics': best.to_dict()
    }


def interactive_filter_builder(
    df: pd.DataFrame,
    available_filters: Dict[str, Union[pd.Series, Callable]],
    target_col: str = 'is_winner',
    pnl_col: str = 'pnl'
) -> List[FilterResult]:
    """
    Construye filtros iterativamente mostrando impacto acumulado.

    Args:
        df: DataFrame original
        available_filters: Filtros disponibles
        target_col: Columna target
        pnl_col: Columna PnL

    Returns:
        Lista de FilterResults en orden de aplicación
    """
    df_current = df.copy()
    applied_filters = []
    results = []

    print(f"Dataset inicial: {len(df)} trades")
    print(f"Win Rate inicial: {df[target_col].mean()*100:.1f}%")
    print(f"PnL inicial: {df[pnl_col].sum():.2f}")
    print("-" * 50)

    for name, condition in available_filters.items():
        # Evaluar sobre datos actuales
        result = simulate_filter(df_current, name, condition, target_col, pnl_col, verbose=False)

        # Solo aplicar si mejora
        if result.win_rate_change > 0 and result.trades_after > len(df) * 0.1:
            print(f"\nAplicando: {name}")
            print(f"  WR: {result.win_rate_before:.1f}% → {result.win_rate_after:.1f}% ({result.win_rate_change:+.1f}%)")
            print(f"  Trades: {result.trades_before} → {result.trades_after}")

            # Aplicar filtro
            if callable(condition):
                mask = condition(df_current)
            else:
                mask = condition.reindex(df_current.index).fillna(False)

            df_current = df_current[mask]
            applied_filters.append(name)
            results.append(result)

    print("\n" + "=" * 50)
    print(f"Filtros aplicados: {len(applied_filters)}")
    print(f"Trades finales: {len(df_current)} ({len(df_current)/len(df)*100:.1f}%)")

    if target_col in df_current.columns:
        print(f"Win Rate final: {df_current[target_col].mean()*100:.1f}%")
    if pnl_col in df_current.columns:
        print(f"PnL final: {df_current[pnl_col].sum():.2f}")

    return results
