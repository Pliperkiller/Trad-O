"""
Análisis de rendimiento por régimen de mercado.
"""

import pandas as pd
import numpy as np
from typing import Dict, Optional, Tuple


def classify_regime(
    df: pd.DataFrame,
    sma_short: int = 50,
    sma_long: int = 200,
    volatility_window: int = 20,
    volatility_threshold: float = 1.5
) -> pd.DataFrame:
    """
    Clasifica el régimen de mercado en cada vela.

    Regímenes de tendencia:
    - bull_strong: precio > SMA200 AND SMA50 > SMA200
    - bull_weak: precio > SMA200 AND SMA50 <= SMA200
    - bear_strong: precio < SMA200 AND SMA50 < SMA200
    - bear_weak: precio < SMA200 AND SMA50 >= SMA200

    Regímenes de volatilidad:
    - low_vol: volatilidad actual < promedio * (1 / threshold)
    - normal_vol: volatilidad normal
    - high_vol: volatilidad actual > promedio * threshold

    Args:
        df: DataFrame con columna 'close'
        sma_short: Período de SMA corta
        sma_long: Período de SMA larga
        volatility_window: Ventana para cálculo de volatilidad
        volatility_threshold: Multiplicador para clasificación

    Returns:
        DataFrame con columnas 'regime_trend' y 'regime_vol' agregadas
    """
    df = df.copy()

    close = df['close']

    # Calcular SMAs
    sma_s = close.rolling(window=sma_short).mean()
    sma_l = close.rolling(window=sma_long).mean()

    # Clasificar tendencia
    conditions = [
        (close > sma_l) & (sma_s > sma_l),   # bull_strong
        (close > sma_l) & (sma_s <= sma_l),  # bull_weak
        (close <= sma_l) & (sma_s < sma_l),  # bear_strong
        (close <= sma_l) & (sma_s >= sma_l), # bear_weak
    ]
    choices = ['bull_strong', 'bull_weak', 'bear_strong', 'bear_weak']

    df['regime_trend'] = np.select(conditions, choices, default='undefined')

    # Calcular volatilidad
    returns = close.pct_change()
    vol_current = returns.rolling(window=volatility_window).std()
    vol_avg = vol_current.rolling(window=100).mean()

    # Clasificar volatilidad
    vol_conditions = [
        vol_current < vol_avg / volatility_threshold,
        vol_current > vol_avg * volatility_threshold,
    ]
    vol_choices = ['low_vol', 'high_vol']

    df['regime_vol'] = np.select(vol_conditions, vol_choices, default='normal_vol')

    # Régimen combinado
    df['regime'] = df['regime_trend'] + '_' + df['regime_vol']

    return df


def analyze_by_regime(
    df_trades: pd.DataFrame,
    df_candles: pd.DataFrame,
    entry_col: str = 'entry_time',
    target_col: str = 'is_winner',
    pnl_col: str = 'pnl'
) -> pd.DataFrame:
    """
    Analiza rendimiento de trades por régimen de mercado.

    Args:
        df_trades: DataFrame de trades
        df_candles: DataFrame de velas con régimen clasificado
        entry_col: Columna de tiempo de entrada
        target_col: Columna target binaria
        pnl_col: Columna de PnL

    Returns:
        DataFrame con métricas por régimen
    """
    # Asegurar que candles tiene clasificación de régimen
    if 'regime_trend' not in df_candles.columns:
        df_candles = classify_regime(df_candles)

    # Mapear régimen a cada trade
    df = df_trades.copy()

    if entry_col not in df.columns:
        raise ValueError(f"Columna '{entry_col}' no encontrada en trades")

    # Asegurar tipos datetime
    if not pd.api.types.is_datetime64_any_dtype(df[entry_col]):
        df[entry_col] = pd.to_datetime(df[entry_col])

    # Asegurar índice datetime en candles
    if not isinstance(df_candles.index, pd.DatetimeIndex):
        if 'timestamp' in df_candles.columns:
            df_candles = df_candles.set_index('timestamp')

    # Mapear régimen
    df['regime_trend'] = None
    df['regime_vol'] = None

    for idx, trade in df.iterrows():
        entry_time = trade[entry_col]
        candle_idx = df_candles.index.get_indexer([entry_time], method='nearest')[0]

        if 0 <= candle_idx < len(df_candles):
            df.loc[idx, 'regime_trend'] = df_candles.iloc[candle_idx]['regime_trend']
            df.loc[idx, 'regime_vol'] = df_candles.iloc[candle_idx].get('regime_vol', 'unknown')

    # Analizar por régimen de tendencia
    results = []

    for regime in df['regime_trend'].unique():
        if pd.isna(regime) or regime == 'undefined':
            continue

        subset = df[df['regime_trend'] == regime]

        if len(subset) < 5:
            continue

        metrics = {
            'regime': regime,
            'n_trades': len(subset),
            'pct_of_total': len(subset) / len(df) * 100,
        }

        if target_col in df.columns:
            metrics['win_rate'] = subset[target_col].mean() * 100

        if pnl_col in df.columns:
            metrics['total_pnl'] = subset[pnl_col].sum()
            metrics['avg_pnl'] = subset[pnl_col].mean()
            metrics['pnl_std'] = subset[pnl_col].std()

        results.append(metrics)

    df_results = pd.DataFrame(results)

    # Ordenar por número de trades
    if 'n_trades' in df_results.columns:
        df_results = df_results.sort_values('n_trades', ascending=False)

    return df_results.reset_index(drop=True)


def plot_regime_performance(
    df_regime: pd.DataFrame,
    figsize: Tuple[int, int] = (14, 6)
) -> None:
    """
    Visualiza rendimiento por régimen.

    Args:
        df_regime: DataFrame de analyze_by_regime
        figsize: Tamaño de figura
    """
    import matplotlib.pyplot as plt

    if df_regime.empty:
        print("No hay datos para visualizar")
        return

    fig, axes = plt.subplots(1, 3, figsize=figsize)

    # Colores por tipo de régimen
    colors = {
        'bull_strong': 'darkgreen',
        'bull_weak': 'lightgreen',
        'bear_strong': 'darkred',
        'bear_weak': 'lightcoral',
    }

    regime_colors = [colors.get(r, 'gray') for r in df_regime['regime']]

    # Número de trades
    axes[0].barh(df_regime['regime'], df_regime['n_trades'], color=regime_colors, alpha=0.7)
    axes[0].set_xlabel('Número de Trades')
    axes[0].set_title('Trades por Régimen')

    # Win Rate
    if 'win_rate' in df_regime.columns:
        axes[1].barh(df_regime['regime'], df_regime['win_rate'], color=regime_colors, alpha=0.7)
        axes[1].axvline(x=50, color='gray', linestyle='--')
        axes[1].set_xlabel('Win Rate (%)')
        axes[1].set_title('Win Rate por Régimen')

    # PnL promedio
    if 'avg_pnl' in df_regime.columns:
        pnl_colors = ['green' if p > 0 else 'red' for p in df_regime['avg_pnl']]
        axes[2].barh(df_regime['regime'], df_regime['avg_pnl'], color=pnl_colors, alpha=0.7)
        axes[2].axvline(x=0, color='gray', linestyle='--')
        axes[2].set_xlabel('PnL Promedio')
        axes[2].set_title('PnL Promedio por Régimen')

    plt.tight_layout()
    plt.show()


def suggest_regime_filters(
    df_regime: pd.DataFrame,
    baseline_win_rate: float,
    min_improvement: float = 5.0
) -> Dict:
    """
    Sugiere filtros basados en análisis de régimen.

    Args:
        df_regime: Resultado de analyze_by_regime
        baseline_win_rate: Win rate base de la estrategia
        min_improvement: Mejora mínima para sugerir

    Returns:
        Dict con regímenes a evitar y buscar
    """
    suggestions = {
        'avoid_regimes': [],
        'prefer_regimes': [],
        'neutral_regimes': []
    }

    if 'win_rate' not in df_regime.columns:
        return suggestions

    for _, row in df_regime.iterrows():
        regime = row['regime']
        wr = row['win_rate']
        n_trades = row['n_trades']

        if n_trades < 10:
            continue

        diff = wr - baseline_win_rate

        if diff < -min_improvement:
            suggestions['avoid_regimes'].append({
                'regime': regime,
                'win_rate': wr,
                'difference': diff,
                'n_trades': n_trades
            })
        elif diff > min_improvement:
            suggestions['prefer_regimes'].append({
                'regime': regime,
                'win_rate': wr,
                'difference': diff,
                'n_trades': n_trades
            })
        else:
            suggestions['neutral_regimes'].append({
                'regime': regime,
                'win_rate': wr,
                'difference': diff,
                'n_trades': n_trades
            })

    return suggestions


def create_regime_filter_condition(
    df_candles: pd.DataFrame,
    avoid_regimes: list
) -> pd.Series:
    """
    Crea condición de filtro para evitar ciertos regímenes.

    Args:
        df_candles: DataFrame con clasificación de régimen
        avoid_regimes: Lista de regímenes a evitar

    Returns:
        Series booleana (True = régimen permitido)
    """
    if 'regime_trend' not in df_candles.columns:
        df_candles = classify_regime(df_candles)

    return ~df_candles['regime_trend'].isin(avoid_regimes)
