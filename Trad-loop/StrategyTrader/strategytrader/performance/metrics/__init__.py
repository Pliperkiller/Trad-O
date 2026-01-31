"""
Performance Metrics Module

Contains all metric calculation functions organized by category:
- Profitability: total return, CAGR, expectancy
- Risk: max drawdown, volatility, VaR, CVaR
- Risk-Adjusted: Sharpe, Sortino, Calmar, Omega
- Consistency: win rate, profit factor, R:R ratio
- Operational: trade counts, durations, streaks
- Mean Reversion: specialized metrics for MR strategies
- Trend Following: specialized metrics for TF strategies
- Advanced: SQN, UPI, composite scores
"""

from .profitability import profitability_metrics
from .risk import risk_metrics
from .risk_adjusted import risk_adjusted_metrics
from .consistency import consistency_metrics
from .operational import operational_metrics
from .mean_reversion import mean_reversion_metrics, mrqs_metric
from .trend_following import trend_following_metrics
from .advanced import advanced_composite_metrics, mrtc_metric

__all__ = [
    'profitability_metrics',
    'risk_metrics',
    'risk_adjusted_metrics',
    'consistency_metrics',
    'operational_metrics',
    'mean_reversion_metrics',
    'mrqs_metric',
    'trend_following_metrics',
    'advanced_composite_metrics',
    'mrtc_metric',
]
