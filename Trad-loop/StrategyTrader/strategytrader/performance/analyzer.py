"""
Performance Analyzer

Main class for calculating all performance metrics.
"""

import pandas as pd
import numpy as np
from typing import Dict, List

from .metrics import (
    profitability_metrics,
    risk_metrics,
    risk_adjusted_metrics,
    consistency_metrics,
    operational_metrics,
    mean_reversion_metrics,
    mrqs_metric,
    trend_following_metrics,
    advanced_composite_metrics,
    mrtc_metric,
)


class PerformanceAnalyzer:
    """
    Class for analyzing trading strategy metrics.

    Example usage:
    --------------
    analyzer = PerformanceAnalyzer(
        equity_curve=strategy.equity_curve,
        trades=pd.DataFrame(strategy.closed_trades),
        initial_capital=10000
    )

    analyzer.print_report()
    metrics = analyzer.calculate_all_metrics()
    """

    def __init__(
        self,
        equity_curve: List[float],
        trades: pd.DataFrame,
        initial_capital: float,
        risk_free_rate: float = 0.02
    ):
        """
        Args:
            equity_curve: List with capital evolution
            trades: DataFrame with closed trades
            initial_capital: Initial capital
            risk_free_rate: Annualized risk-free rate
        """
        self.equity_curve = pd.Series(equity_curve)
        self.trades = trades.copy()
        self.initial_capital = initial_capital
        self.risk_free_rate = risk_free_rate
        self.returns = self.equity_curve.pct_change().dropna()

        if len(self.trades) > 0 and 'exit_time' in self.trades.columns:
            self.trades['exit_time'] = pd.to_datetime(self.trades['exit_time'])
            self.trades['entry_time'] = pd.to_datetime(self.trades['entry_time'])

    def _profitability_metrics(self) -> Dict:
        """Get profitability metrics (for backward compatibility)."""
        return profitability_metrics(
            self.equity_curve, self.trades, self.initial_capital
        )

    def _risk_metrics(self) -> Dict:
        """Get risk metrics (for backward compatibility)."""
        return risk_metrics(self.equity_curve, self.returns)

    def _risk_adjusted_metrics(self) -> Dict:
        """Get risk-adjusted metrics (for backward compatibility)."""
        return risk_adjusted_metrics(
            self.equity_curve, self.returns, self.initial_capital, self.risk_free_rate
        )

    def _consistency_metrics(self) -> Dict:
        """Get consistency metrics (for backward compatibility)."""
        return consistency_metrics(
            self.equity_curve, self.trades, self.initial_capital
        )

    def _operational_metrics(self) -> Dict:
        """Get operational metrics (for backward compatibility)."""
        return operational_metrics(self.trades)

    def calculate_all_metrics(self) -> Dict:
        """Calculate all performance metrics."""
        metrics = {}

        # Profitability metrics
        metrics.update(profitability_metrics(
            self.equity_curve, self.trades, self.initial_capital
        ))

        # Risk metrics
        metrics.update(risk_metrics(self.equity_curve, self.returns))

        # Risk-adjusted metrics
        metrics.update(risk_adjusted_metrics(
            self.equity_curve, self.returns, self.initial_capital, self.risk_free_rate
        ))

        # Consistency metrics
        metrics.update(consistency_metrics(
            self.equity_curve, self.trades, self.initial_capital
        ))

        # Operational metrics
        metrics.update(operational_metrics(self.trades))

        # Mean reversion metrics
        metrics.update(mean_reversion_metrics(
            self.equity_curve, self.trades, self.initial_capital
        ))

        # MRQS metric
        metrics.update(mrqs_metric(self.trades, self.initial_capital, metrics))

        # Trend following metrics
        metrics.update(trend_following_metrics(
            self.trades, self.initial_capital, metrics
        ))

        # Advanced composite metrics
        metrics.update(advanced_composite_metrics(
            self.equity_curve, self.returns, self.trades,
            self.initial_capital, self.risk_free_rate, metrics
        ))

        # MRTC metric
        metrics.update(mrtc_metric(self.trades, self.initial_capital, metrics))

        return metrics

    def print_report(self):
        """Print a complete formatted report."""
        metrics = self.calculate_all_metrics()

        print("\n" + "=" * 70)
        print(" " * 20 + "REPORTE DE PERFORMANCE")
        print("=" * 70)

        # PROFITABILITY
        print("\n[RENTABILIDAD]")
        print(f"  Capital Inicial:        ${metrics['final_capital'] - metrics['total_pnl']:,.2f}")
        print(f"  Capital Final:          ${metrics['final_capital']:,.2f}")
        print(f"  P&L Total:              ${metrics['total_pnl']:,.2f}")
        print(f"  Retorno Total:          {metrics['total_return_pct']:.2f}%")
        print(f"  CAGR:                   {metrics['cagr_pct']:.2f}%")
        print(f"  Expectancy:             ${metrics['expectancy']:.2f}")

        # RISK
        print("\n[RIESGO]")
        print(f"  Max Drawdown:           {metrics['max_drawdown_pct']:.2f}%")
        print(f"  Duracion Max DD:        {metrics['max_drawdown_duration']} periodos")
        print(f"  Volatilidad Anual:      {metrics['volatility_pct']:.2f}%")
        print(f"  VaR 95%:                ${metrics['value_at_risk_95']:,.2f}")

        # EFFICIENCY
        print("\n[EFICIENCIA - Risk-Adjusted]")
        print(f"  Sharpe Ratio:           {metrics['sharpe_ratio']:.2f} {self._rating_sharpe(metrics['sharpe_ratio'])}")
        print(f"  Sortino Ratio:          {metrics['sortino_ratio']:.2f}")
        print(f"  Calmar Ratio:           {metrics['calmar_ratio']:.2f} {self._rating_calmar(metrics['calmar_ratio'])}")
        print(f"  Omega Ratio:            {metrics['omega_ratio']:.2f}")

        # CONSISTENCY
        print("\n[CONSISTENCIA]")
        print(f"  Win Rate:               {metrics['win_rate_pct']:.2f}% {self._rating_winrate(metrics['win_rate_pct'])}")
        print(f"  Profit Factor:          {metrics['profit_factor']:.2f} {self._rating_pf(metrics['profit_factor'])}")
        print(f"  Risk/Reward:            {metrics['risk_reward_ratio']:.2f}")
        print(f"  Recovery Factor:        {metrics['recovery_factor']:.2f}")

        # OPERATIONAL
        print("\n[METRICAS OPERATIVAS]")
        print(f"  Total Trades:           {metrics['total_trades']}")
        print(f"  Trades Ganadores:       {metrics['winning_trades']}")
        print(f"  Trades Perdedores:      {metrics['losing_trades']}")
        print(f"  Duracion Prom:          {metrics['avg_trade_duration_hours']:.1f} horas")
        print(f"  Max Racha Ganadora:     {metrics['max_consecutive_wins']}")
        print(f"  Max Racha Perdedora:    {metrics['max_consecutive_losses']}")

        # MEAN REVERSION
        print("\n[MEAN REVERSION - Targets de Optimizacion]")
        print(f"  Adjusted Profit Factor: {metrics['adjusted_profit_factor']:.2f}")
        print(f"  Expectancy per Trade:   {metrics['expectancy_per_trade']:.4f}%")
        print(f"  Omega Ratio (th=0):     {metrics['omega_ratio_zero']:.2f}")
        print(f"  Worst Trade:            -{metrics['worst_trade_pct']:.2f}%")
        print(f"  MR Score:               {metrics['mean_reversion_score']:.4f} {self._rating_mr_score(metrics['mean_reversion_score'])}")
        print(f"  MR Optimization Target: {metrics['mean_reversion_optimization_target']:.4f}")

        # MRQS
        print("\n[MRQS - Mean Reversion Quality Score (BTC Futuros)]")
        print(f"  MRQS:                   {metrics['mrqs']:.4f} {self._rating_mrqs(metrics['mrqs'])}")
        print(f"  MRQS Raw Score:         {metrics['mrqs_raw']:.4f}")
        print(f"  Trade Penalty:          {metrics['mrqs_trade_penalty']:.2f}x")

        # ADVANCED COMPOSITE
        print("\n[METRICAS COMPUESTAS AVANZADAS]")
        print(f"  SQN (Van Tharp):        {metrics['sqn']:.2f} [{metrics['sqn_score']}]")
        print(f"  R-Expectancy:           {metrics['r_expectancy']:.3f}R")
        print(f"  R-Multiple Mean:        {metrics['r_multiple_mean']:.3f}R")
        print(f"  R-Multiple Std:         {metrics['r_multiple_std']:.3f}R")
        print(f"  Ulcer Index:            {metrics['ulcer_index']:.2f}%")
        print(f"  UPI (Martin Ratio):     {metrics['ulcer_performance_index']:.2f}")
        print(f"  Gain-to-Pain Ratio:     {metrics['gain_to_pain_ratio']:.2f}")
        print(f"  Lake Ratio:             {metrics['lake_ratio']:.4f}")
        print(f"  Composite Score:        {metrics['weighted_composite_score']:.4f} {self._rating_composite(metrics['weighted_composite_score'])}")

        # FINAL VERDICT
        print("\n" + "=" * 70)
        print(self._final_verdict(metrics))
        print("=" * 70 + "\n")

    def _rating_sharpe(self, sharpe: float) -> str:
        if sharpe < 0:
            return "[Malo]"
        elif sharpe < 1:
            return "[Suboptimo]"
        elif sharpe < 2:
            return "[Bueno]"
        elif sharpe < 3:
            return "[Muy Bueno]"
        else:
            return "[Excelente]"

    def _rating_calmar(self, calmar: float) -> str:
        if calmar < 1:
            return "[Bajo]"
        elif calmar < 2:
            return "[Aceptable]"
        elif calmar < 3:
            return "[Bueno]"
        else:
            return "[Excelente]"

    def _rating_winrate(self, wr: float) -> str:
        if wr < 40:
            return "[Bajo]"
        elif wr < 50:
            return "[Aceptable]"
        elif wr < 60:
            return "[Bueno]"
        else:
            return "[Excelente]"

    def _rating_pf(self, pf: float) -> str:
        if pf < 1:
            return "[Perdedora]"
        elif pf < 1.5:
            return "[Marginal]"
        elif pf < 2:
            return "[Bueno]"
        elif pf < 3:
            return "[Muy Bueno]"
        else:
            return "[Excelente]"

    def _rating_mr_score(self, score: float) -> str:
        if score < 0.3:
            return "[Bajo]"
        elif score < 0.5:
            return "[Moderado]"
        elif score < 0.7:
            return "[Bueno]"
        elif score < 0.85:
            return "[Muy Bueno]"
        else:
            return "[Excelente]"

    def _rating_mrqs(self, mrqs: float) -> str:
        if mrqs < 0.3:
            return "[Bajo - No operar]"
        elif mrqs < 0.5:
            return "[Marginal]"
        elif mrqs < 0.7:
            return "[Aceptable]"
        elif mrqs < 0.9:
            return "[Bueno]"
        elif mrqs < 1.1:
            return "[Muy Bueno]"
        else:
            return "[Excelente]"

    def _rating_composite(self, score: float) -> str:
        if score < 0.2:
            return "[Pobre]"
        elif score < 0.35:
            return "[Bajo]"
        elif score < 0.5:
            return "[Moderado]"
        elif score < 0.65:
            return "[Bueno]"
        elif score < 0.8:
            return "[Muy Bueno]"
        else:
            return "[Excelente]"

    def _final_verdict(self, metrics: Dict) -> str:
        """Final verdict on strategy viability."""
        score = 0

        if metrics['sharpe_ratio'] > 1:
            score += 1
        if metrics['sharpe_ratio'] > 2:
            score += 1
        if metrics['profit_factor'] > 1.5:
            score += 1
        if metrics['win_rate_pct'] > 50:
            score += 1
        if metrics['max_drawdown_pct'] > -30:
            score += 1
        if metrics['total_trades'] >= 30:
            score += 1
        if metrics['calmar_ratio'] > 1:
            score += 1

        if score >= 6:
            return "VEREDICTO: ESTRATEGIA VIABLE - Excelentes metricas"
        elif score >= 4:
            return "VEREDICTO: ESTRATEGIA PROMETEDORA - Requiere optimizacion"
        elif score >= 2:
            return "VEREDICTO: ESTRATEGIA MARGINAL - Necesita mejoras significativas"
        else:
            return "VEREDICTO: ESTRATEGIA NO VIABLE - Redisenar completamente"
