"""
Análisis de trades por cuartiles de features.
"""

import pandas as pd
import numpy as np
from typing import Optional, List, Tuple


def analyze_by_quartiles(
    df: pd.DataFrame,
    feature_col: str,
    target_col: str = 'is_winner',
    pnl_col: str = 'pnl',
    n_quantiles: int = 4
) -> pd.DataFrame:
    """
    Analiza rendimiento de trades por cuartiles de una feature.

    Args:
        df: DataFrame con trades y features
        feature_col: Columna de feature a analizar
        target_col: Columna target binaria
        pnl_col: Columna de PnL
        n_quantiles: Número de cuantiles (4 = cuartiles)

    Returns:
        DataFrame con métricas por cuartil:
        - quartile: número del cuartil
        - range: rango de valores de la feature
        - n_trades: número de trades
        - win_rate: tasa de victorias
        - avg_pnl: PnL promedio
        - total_pnl: PnL total
    """
    if feature_col not in df.columns:
        raise ValueError(f"Columna '{feature_col}' no encontrada")

    # Eliminar NaN en la feature
    df_valid = df[df[feature_col].notna()].copy()

    if len(df_valid) < n_quantiles * 5:
        raise ValueError(f"Insuficientes datos para {n_quantiles} cuantiles")

    # Crear cuantiles
    df_valid['quartile'] = pd.qcut(
        df_valid[feature_col],
        q=n_quantiles,
        labels=False,
        duplicates='drop'
    ) + 1

    # Calcular métricas por cuartil
    results = []

    for q in sorted(df_valid['quartile'].unique()):
        subset = df_valid[df_valid['quartile'] == q]

        q_min = subset[feature_col].min()
        q_max = subset[feature_col].max()

        metrics = {
            'quartile': int(q),
            'range': f'{q_min:.2f} - {q_max:.2f}',
            'min_value': q_min,
            'max_value': q_max,
            'n_trades': len(subset),
        }

        # Win rate
        if target_col in df.columns:
            metrics['win_rate'] = subset[target_col].mean() * 100

        # PnL
        if pnl_col in df.columns:
            metrics['avg_pnl'] = subset[pnl_col].mean()
            metrics['total_pnl'] = subset[pnl_col].sum()
            metrics['pnl_std'] = subset[pnl_col].std()

        results.append(metrics)

    return pd.DataFrame(results)


def multi_feature_quartile_analysis(
    df: pd.DataFrame,
    feature_cols: List[str],
    target_col: str = 'is_winner',
    pnl_col: str = 'pnl'
) -> pd.DataFrame:
    """
    Analiza múltiples features por cuartiles.

    Args:
        df: DataFrame con trades y features
        feature_cols: Lista de features a analizar
        target_col: Columna target
        pnl_col: Columna de PnL

    Returns:
        DataFrame resumen con mejor cuartil por feature
    """
    results = []

    for feature in feature_cols:
        try:
            df_q = analyze_by_quartiles(df, feature, target_col, pnl_col)

            # Encontrar mejor cuartil por win rate
            if 'win_rate' in df_q.columns:
                best_wr_idx = df_q['win_rate'].idxmax()
                worst_wr_idx = df_q['win_rate'].idxmin()
            else:
                best_wr_idx = 0
                worst_wr_idx = 0

            # Encontrar mejor cuartil por PnL
            if 'avg_pnl' in df_q.columns:
                best_pnl_idx = df_q['avg_pnl'].idxmax()
            else:
                best_pnl_idx = 0

            results.append({
                'feature': feature,
                'best_wr_quartile': df_q.loc[best_wr_idx, 'quartile'],
                'best_win_rate': df_q.loc[best_wr_idx, 'win_rate'] if 'win_rate' in df_q.columns else None,
                'worst_win_rate': df_q.loc[worst_wr_idx, 'win_rate'] if 'win_rate' in df_q.columns else None,
                'wr_spread': (
                    df_q.loc[best_wr_idx, 'win_rate'] - df_q.loc[worst_wr_idx, 'win_rate']
                ) if 'win_rate' in df_q.columns else None,
                'best_pnl_quartile': df_q.loc[best_pnl_idx, 'quartile'] if 'avg_pnl' in df_q.columns else None,
                'best_avg_pnl': df_q.loc[best_pnl_idx, 'avg_pnl'] if 'avg_pnl' in df_q.columns else None,
            })

        except Exception as e:
            # Silenciar errores de features individuales
            continue

    df_summary = pd.DataFrame(results)

    if 'wr_spread' in df_summary.columns:
        df_summary = df_summary.sort_values('wr_spread', ascending=False)

    return df_summary.reset_index(drop=True)


def plot_quartile_analysis(
    df: pd.DataFrame,
    feature_col: str,
    target_col: str = 'is_winner',
    pnl_col: str = 'pnl',
    figsize: Tuple[int, int] = (12, 5)
) -> None:
    """
    Grafica análisis por cuartiles de una feature.

    Args:
        df: DataFrame con trades y features
        feature_col: Feature a analizar
        target_col: Columna target
        pnl_col: Columna de PnL
        figsize: Tamaño de la figura
    """
    import matplotlib.pyplot as plt

    df_q = analyze_by_quartiles(df, feature_col, target_col, pnl_col)

    fig, axes = plt.subplots(1, 2, figsize=figsize)

    # Win Rate por cuartil
    if 'win_rate' in df_q.columns:
        colors = ['red' if wr < 50 else 'green' for wr in df_q['win_rate']]
        axes[0].bar(df_q['quartile'].astype(str), df_q['win_rate'], color=colors, alpha=0.7)
        axes[0].axhline(y=50, color='gray', linestyle='--', alpha=0.5)
        axes[0].set_xlabel('Cuartil')
        axes[0].set_ylabel('Win Rate (%)')
        axes[0].set_title(f'Win Rate por Cuartil de {feature_col}')

        # Agregar valores
        for i, (q, wr) in enumerate(zip(df_q['quartile'], df_q['win_rate'])):
            axes[0].text(i, wr + 1, f'{wr:.1f}%', ha='center', fontsize=9)

    # PnL por cuartil
    if 'avg_pnl' in df_q.columns:
        colors = ['red' if pnl < 0 else 'green' for pnl in df_q['avg_pnl']]
        axes[1].bar(df_q['quartile'].astype(str), df_q['avg_pnl'], color=colors, alpha=0.7)
        axes[1].axhline(y=0, color='gray', linestyle='--', alpha=0.5)
        axes[1].set_xlabel('Cuartil')
        axes[1].set_ylabel('Avg PnL')
        axes[1].set_title(f'PnL Promedio por Cuartil de {feature_col}')

        for i, (q, pnl) in enumerate(zip(df_q['quartile'], df_q['avg_pnl'])):
            axes[1].text(i, pnl + (abs(pnl) * 0.05), f'{pnl:.2f}', ha='center', fontsize=9)

    plt.tight_layout()
    plt.show()


def suggest_filter_threshold(
    df: pd.DataFrame,
    feature_col: str,
    target_col: str = 'is_winner',
    min_improvement: float = 5.0
) -> Optional[dict]:
    """
    Sugiere umbral de filtro basado en análisis de cuartiles.

    Args:
        df: DataFrame con trades y features
        feature_col: Feature a analizar
        target_col: Columna target
        min_improvement: Mejora mínima en win rate para sugerir filtro

    Returns:
        Dict con sugerencia de filtro o None si no hay mejora significativa
    """
    df_q = analyze_by_quartiles(df, feature_col, target_col)

    if 'win_rate' not in df_q.columns:
        return None

    overall_wr = df[target_col].mean() * 100

    # Buscar cuartiles que mejoren significativamente
    good_quartiles = df_q[df_q['win_rate'] > overall_wr + min_improvement]

    if good_quartiles.empty:
        return None

    # Crear sugerencia de filtro
    best = good_quartiles.loc[good_quartiles['win_rate'].idxmax()]

    return {
        'feature': feature_col,
        'operator': '>=' if best['quartile'] > 2 else '<=',
        'threshold': best['min_value'] if best['quartile'] > 2 else best['max_value'],
        'expected_win_rate': best['win_rate'],
        'baseline_win_rate': overall_wr,
        'improvement': best['win_rate'] - overall_wr,
        'trades_kept_pct': (best['n_trades'] / len(df)) * 100
    }
