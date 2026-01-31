"""
Performance Visualizer

Class for creating advanced performance visualizations and dashboards.
"""

import pandas as pd
import numpy as np
from scipy import stats
import matplotlib.pyplot as plt
import seaborn as sns
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .analyzer import PerformanceAnalyzer

plt.style.use('seaborn-v0_8-darkgrid')
sns.set_palette("husl")


class PerformanceVisualizer:
    """
    Class for creating advanced visualizations.

    Example usage:
    --------------
    visualizer = PerformanceVisualizer(analyzer)
    visualizer.plot_comprehensive_dashboard()
    visualizer.plot_rolling_metrics(window=50)
    """

    def __init__(self, analyzer: 'PerformanceAnalyzer'):
        """
        Args:
            analyzer: PerformanceAnalyzer instance
        """
        self.analyzer = analyzer
        self.equity_curve = analyzer.equity_curve
        self.trades = analyzer.trades
        self.returns = analyzer.returns
        self.initial_capital = analyzer.initial_capital

    def plot_comprehensive_dashboard(self, figsize=(20, 12)):
        """
        Complete dashboard with 6 analysis charts.
        """
        fig = plt.figure(figsize=figsize)
        gs = fig.add_gridspec(3, 3, hspace=0.3, wspace=0.3)

        # 1. Equity Curve with Drawdown
        ax1 = fig.add_subplot(gs[0, :])
        self._plot_equity_with_drawdown(ax1)

        # 2. Returns Distribution
        ax2 = fig.add_subplot(gs[1, 0])
        self._plot_returns_distribution(ax2)

        # 3. P&L per Trade
        ax3 = fig.add_subplot(gs[1, 1])
        self._plot_pnl_per_trade(ax3)

        # 4. Rolling Sharpe Ratio
        ax4 = fig.add_subplot(gs[1, 2])
        self._plot_rolling_sharpe(ax4)

        # 5. Monthly Returns Heatmap
        ax5 = fig.add_subplot(gs[2, :2])
        self._plot_monthly_returns_heatmap(ax5)

        # 6. Underwater Plot
        ax6 = fig.add_subplot(gs[2, 2])
        self._plot_underwater(ax6)

        plt.suptitle('Dashboard Completo de Performance', fontsize=16, fontweight='bold', y=0.995)
        plt.tight_layout()

        return fig

    def _plot_equity_with_drawdown(self, ax):
        """Equity curve with drawdown zones."""
        equity = self.equity_curve.values

        ax.plot(equity, linewidth=2, label='Equity Curve', color='#2E86AB')
        ax.axhline(y=self.initial_capital, color='red', linestyle='--',
                   alpha=0.5, linewidth=1, label='Capital Inicial')

        rolling_max = pd.Series(equity).expanding().max()

        ax.fill_between(range(len(equity)), rolling_max, equity,
                        where=(equity < rolling_max),
                        color='red', alpha=0.2, label='Drawdown')

        ax.set_title('Curva de Equity con Drawdowns', fontsize=12, fontweight='bold')
        ax.set_xlabel('Periodo')
        ax.set_ylabel('Capital ($)')
        ax.legend(loc='best')
        ax.grid(True, alpha=0.3)
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x:,.0f}'))

    def _plot_returns_distribution(self, ax):
        """Returns distribution with statistics."""
        if len(self.trades) == 0:
            ax.text(0.5, 0.5, 'No hay datos de trades',
                    ha='center', va='center', transform=ax.transAxes)
            return

        returns = self.trades['return_pct'].values

        n, bins, patches = ax.hist(returns, bins=30, edgecolor='black',
                                   alpha=0.7, color='#A23B72')

        for i, patch in enumerate(patches):
            if bins[i] < 0:
                patch.set_facecolor('#E63946')
            else:
                patch.set_facecolor('#06A77D')

        ax.axvline(x=0, color='black', linestyle='--', linewidth=2, alpha=0.7)

        mean_return = returns.mean()
        ax.axvline(x=mean_return, color='blue', linestyle='-',
                   linewidth=2, label=f'Media: {mean_return:.2f}%')

        skew = stats.skew(returns)
        kurt = stats.kurtosis(returns)
        textstr = f'Skewness: {skew:.2f}\nKurtosis: {kurt:.2f}'
        ax.text(0.05, 0.95, textstr, transform=ax.transAxes,
                fontsize=9, verticalalignment='top',
                bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

        ax.set_title('Distribucion de Retornos', fontsize=11, fontweight='bold')
        ax.set_xlabel('Retorno (%)')
        ax.set_ylabel('Frecuencia')
        ax.legend(loc='upper right', fontsize=8)
        ax.grid(True, alpha=0.3)

    def _plot_pnl_per_trade(self, ax):
        """Cumulative P&L per trade."""
        if len(self.trades) == 0:
            ax.text(0.5, 0.5, 'No hay datos de trades',
                    ha='center', va='center', transform=ax.transAxes)
            return

        cumulative_pnl = self.trades['pnl'].cumsum()
        trade_numbers = range(1, len(cumulative_pnl) + 1)

        ax.plot(trade_numbers, cumulative_pnl.values,
                linewidth=2, color='#06A77D', marker='o', markersize=3)

        ax.axhline(y=0, color='red', linestyle='--', alpha=0.5, linewidth=1)

        ax.fill_between(trade_numbers, 0, cumulative_pnl.values,
                        where=(cumulative_pnl.values >= 0),
                        color='green', alpha=0.2)
        ax.fill_between(trade_numbers, 0, cumulative_pnl.values,
                        where=(cumulative_pnl.values < 0),
                        color='red', alpha=0.2)

        ax.set_title('P&L Acumulado por Trade', fontsize=11, fontweight='bold')
        ax.set_xlabel('Numero de Trade')
        ax.set_ylabel('P&L Acumulado ($)')
        ax.grid(True, alpha=0.3)
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x:,.0f}'))

    def _plot_rolling_sharpe(self, ax, window=30):
        """Rolling Sharpe Ratio."""
        if len(self.returns) < window:
            ax.text(0.5, 0.5, f'Datos insuficientes (min {window})',
                    ha='center', va='center', transform=ax.transAxes)
            return

        rolling_sharpe = (self.returns.rolling(window=window).mean() /
                          self.returns.rolling(window=window).std()) * np.sqrt(252)

        ax.plot(rolling_sharpe.values, linewidth=2, color='#F18F01')

        ax.axhline(y=0, color='red', linestyle='--', alpha=0.5, linewidth=1)
        ax.axhline(y=1, color='orange', linestyle='--', alpha=0.5, linewidth=1, label='Sharpe = 1')
        ax.axhline(y=2, color='green', linestyle='--', alpha=0.5, linewidth=1, label='Sharpe = 2')

        ax.fill_between(range(len(rolling_sharpe)), 0, rolling_sharpe.values,
                        where=(rolling_sharpe.values >= 1),
                        color='green', alpha=0.2)
        ax.fill_between(range(len(rolling_sharpe)), 0, rolling_sharpe.values,
                        where=(rolling_sharpe.values < 1) & (rolling_sharpe.values >= 0),
                        color='yellow', alpha=0.2)
        ax.fill_between(range(len(rolling_sharpe)), 0, rolling_sharpe.values,
                        where=(rolling_sharpe.values < 0),
                        color='red', alpha=0.2)

        ax.set_title(f'Rolling Sharpe Ratio (ventana={window})', fontsize=11, fontweight='bold')
        ax.set_xlabel('Periodo')
        ax.set_ylabel('Sharpe Ratio')
        ax.legend(loc='best', fontsize=8)
        ax.grid(True, alpha=0.3)

    def _plot_monthly_returns_heatmap(self, ax):
        """Monthly returns heatmap."""
        if len(self.trades) == 0 or 'exit_time' not in self.trades.columns:
            ax.text(0.5, 0.5, 'No hay datos temporales',
                    ha='center', va='center', transform=ax.transAxes)
            return

        trades_copy = self.trades.copy()
        trades_copy['year_month'] = trades_copy['exit_time'].dt.to_period('M')
        monthly_returns = trades_copy.groupby('year_month')['return_pct'].sum()

        if len(monthly_returns) == 0:
            ax.text(0.5, 0.5, 'Datos insuficientes',
                    ha='center', va='center', transform=ax.transAxes)
            return

        monthly_returns.index = monthly_returns.index.to_timestamp()
        monthly_returns_df = monthly_returns.to_frame()
        monthly_returns_df['Year'] = monthly_returns_df.index.year
        monthly_returns_df['Month'] = monthly_returns_df.index.month

        heatmap_data = monthly_returns_df.pivot_table(
            values='return_pct',
            index='Year',
            columns='Month',
            aggfunc='sum'
        )

        sns.heatmap(heatmap_data, annot=True, fmt='.1f', cmap='RdYlGn',
                    center=0, cbar_kws={'label': 'Retorno (%)'},
                    linewidths=0.5, ax=ax)

        ax.set_title('Retornos Mensuales (%)', fontsize=11, fontweight='bold')
        ax.set_xlabel('Mes')
        ax.set_ylabel('Ano')

        month_names = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun',
                       'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']
        xticks = [label.get_text() for label in ax.get_xticklabels()]
        ax.set_xticklabels([month_names[int(float(i)) - 1] if i and float(i) <= 12 else ''
                           for i in xticks], rotation=0)

    def _plot_underwater(self, ax):
        """Underwater plot (drawdown over time)."""
        rolling_max = self.equity_curve.expanding().max()
        drawdown = (self.equity_curve - rolling_max) / rolling_max * 100

        ax.fill_between(range(len(drawdown)), drawdown.values, 0,
                        color='red', alpha=0.5)
        ax.plot(drawdown.values, color='darkred', linewidth=1)

        ax.axhline(y=0, color='black', linestyle='-', linewidth=1)

        max_dd_idx = drawdown.idxmin()
        max_dd_val = drawdown.min()
        ax.plot(max_dd_idx, max_dd_val, 'ro', markersize=8,
                label=f'Max DD: {max_dd_val:.2f}%')

        ax.set_title('Underwater Plot (Drawdown)', fontsize=11, fontweight='bold')
        ax.set_xlabel('Periodo')
        ax.set_ylabel('Drawdown (%)')
        ax.legend(loc='lower right', fontsize=8)
        ax.grid(True, alpha=0.3)
        ax.set_ylim([drawdown.min() * 1.1, 5])

    def plot_rolling_metrics(self, window=50, figsize=(15, 10)):
        """
        Rolling metrics charts over time.
        """
        if len(self.returns) < window:
            print(f"Error: Se necesitan al menos {window} periodos de datos")
            return

        fig, axes = plt.subplots(2, 2, figsize=figsize)

        # 1. Rolling Return
        rolling_return = self.returns.rolling(window=window).mean() * 252 * 100
        axes[0, 0].plot(rolling_return.values, linewidth=2, color='#2E86AB')
        axes[0, 0].axhline(y=0, color='red', linestyle='--', alpha=0.5)
        axes[0, 0].set_title(f'Retorno Anualizado Rodante (ventana={window})',
                             fontsize=11, fontweight='bold')
        axes[0, 0].set_xlabel('Periodo')
        axes[0, 0].set_ylabel('Retorno Anualizado (%)')
        axes[0, 0].grid(True, alpha=0.3)

        # 2. Rolling Volatility
        rolling_vol = self.returns.rolling(window=window).std() * np.sqrt(252) * 100
        axes[0, 1].plot(rolling_vol.values, linewidth=2, color='#E63946')
        axes[0, 1].set_title(f'Volatilidad Rodante (ventana={window})',
                             fontsize=11, fontweight='bold')
        axes[0, 1].set_xlabel('Periodo')
        axes[0, 1].set_ylabel('Volatilidad Anualizada (%)')
        axes[0, 1].grid(True, alpha=0.3)

        # 3. Rolling Sharpe
        rolling_sharpe = (self.returns.rolling(window=window).mean() /
                          self.returns.rolling(window=window).std()) * np.sqrt(252)
        axes[1, 0].plot(rolling_sharpe.values, linewidth=2, color='#06A77D')
        axes[1, 0].axhline(y=0, color='red', linestyle='--', alpha=0.5)
        axes[1, 0].axhline(y=1, color='orange', linestyle='--', alpha=0.5)
        axes[1, 0].axhline(y=2, color='green', linestyle='--', alpha=0.5)
        axes[1, 0].set_title(f'Sharpe Ratio Rodante (ventana={window})',
                             fontsize=11, fontweight='bold')
        axes[1, 0].set_xlabel('Periodo')
        axes[1, 0].set_ylabel('Sharpe Ratio')
        axes[1, 0].grid(True, alpha=0.3)

        # 4. Rolling Max Drawdown
        rolling_max_dd = []
        for i in range(window, len(self.equity_curve)):
            window_data = self.equity_curve.iloc[i - window:i]
            rolling_max = window_data.expanding().max()
            dd = ((window_data - rolling_max) / rolling_max * 100).min()
            rolling_max_dd.append(dd)

        axes[1, 1].plot(rolling_max_dd, linewidth=2, color='#F18F01')
        axes[1, 1].axhline(y=-20, color='orange', linestyle='--', alpha=0.5, label='DD -20%')
        axes[1, 1].axhline(y=-30, color='red', linestyle='--', alpha=0.5, label='DD -30%')
        axes[1, 1].set_title(f'Max Drawdown Rodante (ventana={window})',
                             fontsize=11, fontweight='bold')
        axes[1, 1].set_xlabel('Periodo')
        axes[1, 1].set_ylabel('Max Drawdown (%)')
        axes[1, 1].legend(loc='lower right', fontsize=8)
        axes[1, 1].grid(True, alpha=0.3)

        plt.tight_layout()
        plt.suptitle('Metricas Rodantes en el Tiempo', fontsize=14,
                     fontweight='bold', y=1.00)
        plt.show()

        return fig

    def plot_trade_analysis(self, figsize=(15, 8)):
        """
        Detailed analysis of individual trades.
        """
        if len(self.trades) == 0:
            print("No hay datos de trades para analizar")
            return

        fig, axes = plt.subplots(2, 2, figsize=figsize)

        # 1. Wins vs Losses
        wins = self.trades[self.trades['pnl'] > 0]['pnl']
        losses = self.trades[self.trades['pnl'] < 0]['pnl']

        axes[0, 0].hist([wins, losses], bins=20, label=['Wins', 'Losses'],
                        color=['green', 'red'], alpha=0.7, edgecolor='black')
        axes[0, 0].set_title('Distribucion de Wins vs Losses',
                             fontsize=11, fontweight='bold')
        axes[0, 0].set_xlabel('P&L ($)')
        axes[0, 0].set_ylabel('Frecuencia')
        axes[0, 0].legend()
        axes[0, 0].grid(True, alpha=0.3)

        # 2. P&L per Trade (bars)
        colors = ['green' if x > 0 else 'red' for x in self.trades['pnl']]
        axes[0, 1].bar(range(len(self.trades)), self.trades['pnl'],
                       color=colors, alpha=0.7, edgecolor='black')
        axes[0, 1].axhline(y=0, color='black', linestyle='-', linewidth=1)
        axes[0, 1].set_title('P&L por Trade Individual',
                             fontsize=11, fontweight='bold')
        axes[0, 1].set_xlabel('Trade #')
        axes[0, 1].set_ylabel('P&L ($)')
        axes[0, 1].grid(True, alpha=0.3)

        # 3. Duration vs P&L
        if 'duration' in self.trades.columns:
            scatter_colors = ['green' if x > 0 else 'red' for x in self.trades['pnl']]
            axes[1, 0].scatter(self.trades['duration'], self.trades['pnl'],
                               c=scatter_colors, alpha=0.6, edgecolors='black', s=50)
            axes[1, 0].axhline(y=0, color='black', linestyle='--', alpha=0.5)
            axes[1, 0].set_title('Duracion vs P&L', fontsize=11, fontweight='bold')
            axes[1, 0].set_xlabel('Duracion (horas)')
            axes[1, 0].set_ylabel('P&L ($)')
            axes[1, 0].grid(True, alpha=0.3)
        else:
            axes[1, 0].text(0.5, 0.5, 'Sin datos de duracion',
                            ha='center', va='center', transform=axes[1, 0].transAxes)

        # 4. Return distribution by quartile
        if 'return_pct' in self.trades.columns:
            returns = self.trades['return_pct']
            axes[1, 1].boxplot([returns[returns < 0], returns[returns >= 0]],
                               labels=['Losses', 'Wins'])
            axes[1, 1].set_title('Distribucion de Retornos', fontsize=11, fontweight='bold')
            axes[1, 1].set_ylabel('Retorno (%)')
            axes[1, 1].grid(True, alpha=0.3)
        else:
            axes[1, 1].text(0.5, 0.5, 'Sin datos de retorno',
                            ha='center', va='center', transform=axes[1, 1].transAxes)

        plt.tight_layout()
        plt.suptitle('Analisis Detallado de Trades', fontsize=14, fontweight='bold', y=1.00)
        plt.show()

        return fig

    def plot_risk_analysis(self, figsize=(15, 10)):
        """
        Risk analysis charts showing various risk metrics.
        """
        fig, axes = plt.subplots(2, 2, figsize=figsize)

        # 1. Drawdown over time
        rolling_max = self.equity_curve.expanding().max()
        drawdown = (self.equity_curve - rolling_max) / rolling_max * 100

        axes[0, 0].fill_between(range(len(drawdown)), drawdown.values, 0,
                                color='red', alpha=0.5)
        axes[0, 0].plot(drawdown.values, color='darkred', linewidth=1)
        axes[0, 0].axhline(y=0, color='black', linestyle='-', linewidth=1)
        axes[0, 0].set_title('Drawdown en el Tiempo', fontsize=11, fontweight='bold')
        axes[0, 0].set_xlabel('Periodo')
        axes[0, 0].set_ylabel('Drawdown (%)')
        axes[0, 0].grid(True, alpha=0.3)

        # 2. Returns volatility
        if len(self.returns) >= 30:
            rolling_vol = self.returns.rolling(window=30).std() * np.sqrt(252) * 100
            axes[0, 1].plot(rolling_vol.values, linewidth=2, color='#E63946')
            axes[0, 1].set_title('Volatilidad Rodante (30 periodos)', fontsize=11, fontweight='bold')
            axes[0, 1].set_xlabel('Periodo')
            axes[0, 1].set_ylabel('Volatilidad Anualizada (%)')
            axes[0, 1].grid(True, alpha=0.3)
        else:
            axes[0, 1].text(0.5, 0.5, 'Datos insuficientes para volatilidad rodante',
                           ha='center', va='center', transform=axes[0, 1].transAxes)

        # 3. VaR analysis
        if len(self.returns) > 0:
            var_levels = [0.01, 0.05, 0.10]
            var_values = [np.percentile(self.returns, level * 100) * 100 for level in var_levels]
            bars = axes[1, 0].barh([f'VaR {int(l*100)}%' for l in var_levels], var_values,
                                   color=['darkred', 'red', 'salmon'])
            axes[1, 0].set_title('Value at Risk por Nivel', fontsize=11, fontweight='bold')
            axes[1, 0].set_xlabel('VaR (%)')
            axes[1, 0].axvline(x=0, color='black', linestyle='--', alpha=0.5)
            axes[1, 0].grid(True, alpha=0.3)
            for bar, val in zip(bars, var_values):
                axes[1, 0].text(val - 0.1, bar.get_y() + bar.get_height()/2,
                               f'{val:.2f}%', va='center', ha='right', fontsize=9)
        else:
            axes[1, 0].text(0.5, 0.5, 'Sin datos de retornos',
                           ha='center', va='center', transform=axes[1, 0].transAxes)

        # 4. Sortino downside deviation
        if len(self.returns) > 0:
            negative_returns = self.returns[self.returns < 0]
            if len(negative_returns) > 1:
                axes[1, 1].hist(negative_returns * 100, bins=20, color='red', alpha=0.7,
                               edgecolor='black')
                downside_dev = negative_returns.std() * np.sqrt(252) * 100
                axes[1, 1].axvline(x=-downside_dev/np.sqrt(252), color='darkred',
                                  linestyle='--', linewidth=2,
                                  label=f'Downside Dev: {downside_dev:.1f}% ann.')
                axes[1, 1].set_title('Distribucion de Retornos Negativos', fontsize=11, fontweight='bold')
                axes[1, 1].set_xlabel('Retorno (%)')
                axes[1, 1].set_ylabel('Frecuencia')
                axes[1, 1].legend(loc='upper left', fontsize=8)
                axes[1, 1].grid(True, alpha=0.3)
            else:
                axes[1, 1].text(0.5, 0.5, 'Pocos retornos negativos',
                               ha='center', va='center', transform=axes[1, 1].transAxes)
        else:
            axes[1, 1].text(0.5, 0.5, 'Sin datos de retornos',
                           ha='center', va='center', transform=axes[1, 1].transAxes)

        plt.tight_layout()
        plt.suptitle('Analisis de Riesgo', fontsize=14, fontweight='bold', y=1.00)
        plt.show()

        return fig
