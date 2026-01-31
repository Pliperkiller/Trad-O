"""
Heatmaps para visualización de resultados de optimización.
"""

import pandas as pd
import numpy as np
from typing import Tuple, Optional


def plot_parameter_heatmap(
    df_results: pd.DataFrame,
    x_param: str,
    y_param: str,
    value_col: str = 'win_rate_change',
    figsize: Tuple[int, int] = (10, 8),
    cmap: str = 'RdYlGn',
    title: Optional[str] = None
) -> None:
    """
    Grafica heatmap de resultados de grid search de parámetros.

    Args:
        df_results: DataFrame con resultados
        x_param: Parámetro para eje X
        y_param: Parámetro para eje Y
        value_col: Columna de valores a mostrar
        figsize: Tamaño de figura
        cmap: Colormap
        title: Título (auto-generado si None)
    """
    import matplotlib.pyplot as plt

    if x_param not in df_results.columns or y_param not in df_results.columns:
        raise ValueError(f"Parámetros no encontrados en DataFrame")

    # Crear pivot table
    pivot = df_results.pivot_table(
        index=y_param,
        columns=x_param,
        values=value_col,
        aggfunc='mean'
    )

    fig, ax = plt.subplots(figsize=figsize)

    im = ax.imshow(pivot.values, cmap=cmap, aspect='auto')

    # Labels
    ax.set_xticks(range(len(pivot.columns)))
    ax.set_xticklabels([f'{v:.2g}' for v in pivot.columns], rotation=45)
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels([f'{v:.2g}' for v in pivot.index])

    ax.set_xlabel(x_param)
    ax.set_ylabel(y_param)

    if title is None:
        title = f'{value_col} by {x_param} and {y_param}'
    ax.set_title(title)

    # Colorbar
    plt.colorbar(im, ax=ax, label=value_col)

    # Valores en celdas
    for i in range(len(pivot.index)):
        for j in range(len(pivot.columns)):
            val = pivot.values[i, j]
            if not np.isnan(val):
                # Determinar color del texto
                vmin, vmax = np.nanmin(pivot.values), np.nanmax(pivot.values)
                normalized = (val - vmin) / (vmax - vmin) if vmax > vmin else 0.5
                color = 'white' if normalized > 0.7 or normalized < 0.3 else 'black'
                ax.text(j, i, f'{val:.1f}', ha='center', va='center', color=color, fontsize=8)

    plt.tight_layout()
    plt.show()


def plot_time_heatmap(
    df_trades: pd.DataFrame,
    date_col: str = 'entry_time',
    value_col: str = 'pnl',
    agg_func: str = 'sum',
    figsize: Tuple[int, int] = (14, 8)
) -> None:
    """
    Grafica heatmap de rendimiento por día de semana y hora.

    Args:
        df_trades: DataFrame de trades
        date_col: Columna de fecha
        value_col: Columna de valor
        agg_func: Función de agregación ('sum', 'mean', 'count')
        figsize: Tamaño de figura
    """
    import matplotlib.pyplot as plt

    if date_col not in df_trades.columns:
        raise ValueError(f"Columna '{date_col}' no encontrada")

    df = df_trades.copy()
    df[date_col] = pd.to_datetime(df[date_col])
    df['hour'] = df[date_col].dt.hour
    df['weekday'] = df[date_col].dt.dayofweek

    # Pivot table
    pivot = df.pivot_table(
        index='weekday',
        columns='hour',
        values=value_col,
        aggfunc=agg_func
    )

    # Rellenar horas faltantes
    all_hours = range(24)
    for hour in all_hours:
        if hour not in pivot.columns:
            pivot[hour] = np.nan
    pivot = pivot[sorted(pivot.columns)]

    # Rellenar días faltantes
    all_days = range(7)
    for day in all_days:
        if day not in pivot.index:
            pivot.loc[day] = np.nan
    pivot = pivot.sort_index()

    fig, ax = plt.subplots(figsize=figsize)

    # Determinar colormap basado en valores
    if pivot.values[~np.isnan(pivot.values)].min() < 0:
        cmap = 'RdYlGn'
        center = 0
    else:
        cmap = 'YlGn'
        center = None

    im = ax.imshow(pivot.values, cmap=cmap, aspect='auto')

    # Labels
    ax.set_xticks(range(24))
    ax.set_xticklabels([f'{h:02d}:00' for h in range(24)], rotation=45, ha='right')
    ax.set_yticks(range(7))
    ax.set_yticklabels(['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'])

    ax.set_xlabel('Hora')
    ax.set_ylabel('Día de Semana')
    ax.set_title(f'{value_col.title()} por Día y Hora ({agg_func})')

    plt.colorbar(im, ax=ax, label=value_col)

    plt.tight_layout()
    plt.show()


def plot_correlation_heatmap(
    df: pd.DataFrame,
    feature_cols: list,
    figsize: Tuple[int, int] = (12, 10),
    cmap: str = 'RdYlBu_r'
) -> None:
    """
    Grafica heatmap de correlación entre features.

    Args:
        df: DataFrame con features
        feature_cols: Lista de columnas de features
        figsize: Tamaño de figura
        cmap: Colormap
    """
    import matplotlib.pyplot as plt

    # Calcular correlación
    corr = df[feature_cols].corr()

    fig, ax = plt.subplots(figsize=figsize)

    im = ax.imshow(corr.values, cmap=cmap, vmin=-1, vmax=1)

    # Labels
    ax.set_xticks(range(len(feature_cols)))
    ax.set_xticklabels(feature_cols, rotation=90, ha='center', fontsize=8)
    ax.set_yticks(range(len(feature_cols)))
    ax.set_yticklabels(feature_cols, fontsize=8)

    ax.set_title('Correlación entre Features')

    plt.colorbar(im, ax=ax, label='Correlación')

    plt.tight_layout()
    plt.show()


def plot_win_rate_heatmap(
    df_trades: pd.DataFrame,
    feature1: str,
    feature2: str,
    n_bins: int = 5,
    figsize: Tuple[int, int] = (10, 8)
) -> None:
    """
    Grafica heatmap de win rate por rangos de dos features.

    Args:
        df_trades: DataFrame de trades con features
        feature1: Primera feature (eje X)
        feature2: Segunda feature (eje Y)
        n_bins: Número de bins por feature
        figsize: Tamaño de figura
    """
    import matplotlib.pyplot as plt

    if 'is_winner' not in df_trades.columns:
        raise ValueError("Columna 'is_winner' requerida")

    df = df_trades.copy()

    # Crear bins
    df['bin1'] = pd.qcut(df[feature1], q=n_bins, labels=False, duplicates='drop')
    df['bin2'] = pd.qcut(df[feature2], q=n_bins, labels=False, duplicates='drop')

    # Pivot para win rate
    pivot_wr = df.pivot_table(
        index='bin2',
        columns='bin1',
        values='is_winner',
        aggfunc='mean'
    ) * 100

    # Pivot para count
    pivot_n = df.pivot_table(
        index='bin2',
        columns='bin1',
        values='is_winner',
        aggfunc='count'
    )

    fig, ax = plt.subplots(figsize=figsize)

    im = ax.imshow(pivot_wr.values, cmap='RdYlGn', vmin=30, vmax=70, aspect='auto')

    # Labels (rangos de valores)
    x_labels = []
    for i in range(n_bins):
        subset = df[df['bin1'] == i][feature1]
        if len(subset) > 0:
            x_labels.append(f'{subset.min():.2f}-{subset.max():.2f}')
        else:
            x_labels.append('')

    y_labels = []
    for i in range(n_bins):
        subset = df[df['bin2'] == i][feature2]
        if len(subset) > 0:
            y_labels.append(f'{subset.min():.2f}-{subset.max():.2f}')
        else:
            y_labels.append('')

    ax.set_xticks(range(len(x_labels)))
    ax.set_xticklabels(x_labels, rotation=45, ha='right', fontsize=8)
    ax.set_yticks(range(len(y_labels)))
    ax.set_yticklabels(y_labels, fontsize=8)

    ax.set_xlabel(feature1)
    ax.set_ylabel(feature2)
    ax.set_title(f'Win Rate (%) por {feature1} y {feature2}')

    # Valores y counts en celdas
    for i in range(pivot_wr.shape[0]):
        for j in range(pivot_wr.shape[1]):
            wr = pivot_wr.values[i, j]
            n = pivot_n.values[i, j]
            if not np.isnan(wr):
                color = 'white' if wr > 60 or wr < 40 else 'black'
                ax.text(j, i, f'{wr:.0f}%\n(n={int(n)})', ha='center', va='center',
                        color=color, fontsize=8)

    plt.colorbar(im, ax=ax, label='Win Rate (%)')

    plt.tight_layout()
    plt.show()
