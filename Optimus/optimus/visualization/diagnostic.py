"""
Gráficos de diagnóstico para análisis de trades.
"""

import pandas as pd
import numpy as np
from typing import Tuple, Optional


def plot_pnl_distribution(
    df_trades: pd.DataFrame,
    pnl_col: str = 'pnl',
    bins: int = 50,
    figsize: Tuple[int, int] = (12, 5)
) -> None:
    """
    Grafica distribución de PnL de trades.

    Args:
        df_trades: DataFrame de trades
        pnl_col: Columna de PnL
        bins: Número de bins del histograma
        figsize: Tamaño de figura
    """
    import matplotlib.pyplot as plt

    if pnl_col not in df_trades.columns:
        raise ValueError(f"Columna '{pnl_col}' no encontrada")

    pnl = df_trades[pnl_col].dropna()

    fig, axes = plt.subplots(1, 2, figsize=figsize)

    # Histograma
    colors = ['green' if p > 0 else 'red' for p in np.histogram_bin_edges(pnl, bins=bins)[:-1]]
    n, bins_edges, patches = axes[0].hist(pnl, bins=bins, edgecolor='black', alpha=0.7)

    # Colorear barras
    for i, (patch, edge) in enumerate(zip(patches, bins_edges[:-1])):
        if edge < 0:
            patch.set_facecolor('red')
        else:
            patch.set_facecolor('green')

    axes[0].axvline(x=0, color='gray', linestyle='--')
    axes[0].axvline(x=pnl.mean(), color='blue', linestyle='-', label=f'Media: {pnl.mean():.2f}')
    axes[0].axvline(x=pnl.median(), color='orange', linestyle='-', label=f'Mediana: {pnl.median():.2f}')
    axes[0].set_xlabel('PnL')
    axes[0].set_ylabel('Frecuencia')
    axes[0].set_title('Distribución de PnL')
    axes[0].legend()

    # Box plot
    winners = pnl[pnl > 0]
    losers = pnl[pnl <= 0]

    bp = axes[1].boxplot([losers, winners], labels=['Perdedores', 'Ganadores'], patch_artist=True)
    bp['boxes'][0].set_facecolor('lightcoral')
    bp['boxes'][1].set_facecolor('lightgreen')
    axes[1].axhline(y=0, color='gray', linestyle='--')
    axes[1].set_ylabel('PnL')
    axes[1].set_title('Box Plot: Ganadores vs Perdedores')

    plt.tight_layout()
    plt.show()

    # Estadísticas
    print(f"\nEstadísticas de PnL:")
    print(f"  Total trades: {len(pnl)}")
    print(f"  Ganadores: {len(winners)} ({len(winners)/len(pnl)*100:.1f}%)")
    print(f"  Perdedores: {len(losers)} ({len(losers)/len(pnl)*100:.1f}%)")
    print(f"  Media: {pnl.mean():.4f}")
    print(f"  Mediana: {pnl.median():.4f}")
    print(f"  Std: {pnl.std():.4f}")
    print(f"  Skewness: {pnl.skew():.4f}")


def plot_cumulative_pnl(
    df_trades: pd.DataFrame,
    pnl_col: str = 'pnl',
    date_col: str = 'exit_time',
    figsize: Tuple[int, int] = (14, 6)
) -> None:
    """
    Grafica PnL acumulado a lo largo del tiempo.

    Args:
        df_trades: DataFrame de trades
        pnl_col: Columna de PnL
        date_col: Columna de fecha
        figsize: Tamaño de figura
    """
    import matplotlib.pyplot as plt

    df = df_trades.copy()

    # Asegurar orden por fecha
    if date_col in df.columns:
        df = df.sort_values(date_col)

    # Calcular acumulado
    df['cumulative_pnl'] = df[pnl_col].cumsum()

    fig, ax = plt.subplots(figsize=figsize)

    if date_col in df.columns and pd.api.types.is_datetime64_any_dtype(df[date_col]):
        x = df[date_col]
    else:
        x = range(len(df))

    # Colorear según tendencia
    ax.fill_between(x, 0, df['cumulative_pnl'],
                    where=df['cumulative_pnl'] >= 0, color='green', alpha=0.3)
    ax.fill_between(x, 0, df['cumulative_pnl'],
                    where=df['cumulative_pnl'] < 0, color='red', alpha=0.3)
    ax.plot(x, df['cumulative_pnl'], color='blue', linewidth=1.5)

    ax.axhline(y=0, color='gray', linestyle='--')
    ax.set_xlabel('Fecha' if date_col in df.columns else 'Trade #')
    ax.set_ylabel('PnL Acumulado')
    ax.set_title('Curva de Equity')
    ax.grid(alpha=0.3)

    plt.tight_layout()
    plt.show()

    # Calcular drawdown
    cummax = df['cumulative_pnl'].cummax()
    drawdown = df['cumulative_pnl'] - cummax
    max_dd = drawdown.min()

    print(f"\nMétricas de Equity:")
    print(f"  PnL Final: {df['cumulative_pnl'].iloc[-1]:.2f}")
    print(f"  PnL Máximo: {df['cumulative_pnl'].max():.2f}")
    print(f"  Max Drawdown: {max_dd:.2f}")


def plot_monthly_performance(
    df_trades: pd.DataFrame,
    pnl_col: str = 'pnl',
    date_col: str = 'exit_time',
    figsize: Tuple[int, int] = (14, 8)
) -> None:
    """
    Grafica rendimiento mensual.

    Args:
        df_trades: DataFrame de trades
        pnl_col: Columna de PnL
        date_col: Columna de fecha
        figsize: Tamaño de figura
    """
    import matplotlib.pyplot as plt

    if date_col not in df_trades.columns:
        raise ValueError(f"Columna '{date_col}' no encontrada")

    df = df_trades.copy()
    df[date_col] = pd.to_datetime(df[date_col])
    df['year_month'] = df[date_col].dt.to_period('M')

    # Agrupar por mes
    monthly = df.groupby('year_month').agg({
        pnl_col: ['sum', 'count', 'mean']
    }).reset_index()
    monthly.columns = ['period', 'total_pnl', 'n_trades', 'avg_pnl']

    fig, axes = plt.subplots(2, 1, figsize=figsize)

    # PnL mensual
    colors = ['green' if p > 0 else 'red' for p in monthly['total_pnl']]
    axes[0].bar(range(len(monthly)), monthly['total_pnl'], color=colors, alpha=0.7)
    axes[0].axhline(y=0, color='gray', linestyle='--')
    axes[0].set_xticks(range(len(monthly)))
    axes[0].set_xticklabels([str(p) for p in monthly['period']], rotation=45, ha='right')
    axes[0].set_ylabel('PnL')
    axes[0].set_title('PnL Mensual')

    # Número de trades mensual
    axes[1].bar(range(len(monthly)), monthly['n_trades'], color='steelblue', alpha=0.7)
    axes[1].set_xticks(range(len(monthly)))
    axes[1].set_xticklabels([str(p) for p in monthly['period']], rotation=45, ha='right')
    axes[1].set_ylabel('Número de Trades')
    axes[1].set_title('Trades por Mes')

    plt.tight_layout()
    plt.show()

    # Resumen
    profitable_months = (monthly['total_pnl'] > 0).sum()
    print(f"\nResumen Mensual:")
    print(f"  Meses totales: {len(monthly)}")
    print(f"  Meses rentables: {profitable_months} ({profitable_months/len(monthly)*100:.1f}%)")
    print(f"  Mejor mes: {monthly['total_pnl'].max():.2f}")
    print(f"  Peor mes: {monthly['total_pnl'].min():.2f}")


def plot_close_reasons(
    df_trades: pd.DataFrame,
    reason_col: str = 'close_reason',
    pnl_col: str = 'pnl',
    figsize: Tuple[int, int] = (12, 5)
) -> None:
    """
    Grafica análisis por razón de cierre.

    Args:
        df_trades: DataFrame de trades
        reason_col: Columna de razón de cierre
        pnl_col: Columna de PnL
        figsize: Tamaño de figura
    """
    import matplotlib.pyplot as plt

    if reason_col not in df_trades.columns:
        print(f"Columna '{reason_col}' no encontrada")
        return

    # Agrupar por razón
    by_reason = df_trades.groupby(reason_col).agg({
        pnl_col: ['sum', 'count', 'mean']
    }).reset_index()
    by_reason.columns = ['reason', 'total_pnl', 'n_trades', 'avg_pnl']

    fig, axes = plt.subplots(1, 2, figsize=figsize)

    # Pie chart de trades
    axes[0].pie(by_reason['n_trades'], labels=by_reason['reason'],
                autopct='%1.1f%%', startangle=90)
    axes[0].set_title('Distribución de Trades por Razón de Cierre')

    # PnL por razón
    colors = ['green' if p > 0 else 'red' for p in by_reason['avg_pnl']]
    axes[1].barh(by_reason['reason'], by_reason['avg_pnl'], color=colors, alpha=0.7)
    axes[1].axvline(x=0, color='gray', linestyle='--')
    axes[1].set_xlabel('PnL Promedio')
    axes[1].set_title('PnL Promedio por Razón de Cierre')

    plt.tight_layout()
    plt.show()


def plot_diagnostic_dashboard(
    df_trades: pd.DataFrame,
    pnl_col: str = 'pnl',
    date_col: str = 'exit_time',
    figsize: Tuple[int, int] = (16, 12)
) -> None:
    """
    Dashboard completo de diagnóstico.

    Args:
        df_trades: DataFrame de trades
        pnl_col: Columna de PnL
        date_col: Columna de fecha
        figsize: Tamaño de figura
    """
    import matplotlib.pyplot as plt

    fig = plt.figure(figsize=figsize)

    # Layout: 3 filas x 2 columnas
    ax1 = fig.add_subplot(3, 2, 1)  # Distribución PnL
    ax2 = fig.add_subplot(3, 2, 2)  # Box plot
    ax3 = fig.add_subplot(3, 2, (3, 4))  # Curva equity
    ax4 = fig.add_subplot(3, 2, 5)  # Win rate por hora
    ax5 = fig.add_subplot(3, 2, 6)  # Win rate por día semana

    pnl = df_trades[pnl_col].dropna()

    # 1. Distribución PnL
    ax1.hist(pnl, bins=30, edgecolor='black', alpha=0.7,
             color=['red' if pnl.mean() < 0 else 'green'][0])
    ax1.axvline(x=0, color='gray', linestyle='--')
    ax1.axvline(x=pnl.mean(), color='blue', linestyle='-', alpha=0.7)
    ax1.set_title('Distribución de PnL')
    ax1.set_xlabel('PnL')

    # 2. Box plot
    winners = pnl[pnl > 0]
    losers = pnl[pnl <= 0]
    bp = ax2.boxplot([losers if len(losers) > 0 else [0],
                      winners if len(winners) > 0 else [0]],
                     labels=['Losers', 'Winners'], patch_artist=True)
    if len(losers) > 0:
        bp['boxes'][0].set_facecolor('lightcoral')
    if len(winners) > 0:
        bp['boxes'][1].set_facecolor('lightgreen')
    ax2.set_title('Ganadores vs Perdedores')

    # 3. Curva equity
    df_sorted = df_trades.sort_values(date_col) if date_col in df_trades.columns else df_trades
    cum_pnl = df_sorted[pnl_col].cumsum()
    ax3.fill_between(range(len(cum_pnl)), 0, cum_pnl,
                     where=cum_pnl >= 0, color='green', alpha=0.3)
    ax3.fill_between(range(len(cum_pnl)), 0, cum_pnl,
                     where=cum_pnl < 0, color='red', alpha=0.3)
    ax3.plot(cum_pnl.values, color='blue', linewidth=1)
    ax3.axhline(y=0, color='gray', linestyle='--')
    ax3.set_title('Curva de Equity')
    ax3.set_xlabel('Trade #')

    # 4. Win rate por hora (si hay datos de fecha)
    if date_col in df_trades.columns:
        df_trades_copy = df_trades.copy()
        df_trades_copy[date_col] = pd.to_datetime(df_trades_copy[date_col])
        df_trades_copy['hour'] = df_trades_copy[date_col].dt.hour

        if 'is_winner' in df_trades_copy.columns:
            hourly_wr = df_trades_copy.groupby('hour')['is_winner'].mean() * 100
            ax4.bar(hourly_wr.index, hourly_wr.values, color='steelblue', alpha=0.7)
            ax4.axhline(y=50, color='gray', linestyle='--')
            ax4.set_xlabel('Hora')
            ax4.set_ylabel('Win Rate (%)')
            ax4.set_title('Win Rate por Hora')

            # 5. Win rate por día de semana
            df_trades_copy['weekday'] = df_trades_copy[date_col].dt.dayofweek
            daily_wr = df_trades_copy.groupby('weekday')['is_winner'].mean() * 100
            days = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']
            ax5.bar([days[i] for i in daily_wr.index], daily_wr.values, color='steelblue', alpha=0.7)
            ax5.axhline(y=50, color='gray', linestyle='--')
            ax5.set_xlabel('Día')
            ax5.set_ylabel('Win Rate (%)')
            ax5.set_title('Win Rate por Día')

    plt.tight_layout()
    plt.show()
