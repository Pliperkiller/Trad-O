"""
Performance Analysis Module (Backward Compatibility)

This file re-exports from the modularized performance/ package
for backward compatibility with existing code.

For new code, prefer importing directly from the package:
    from strategytrader.performance import PerformanceAnalyzer, PerformanceVisualizer

Module Structure:
-----------------
performance/
├── __init__.py           # Package exports
├── analyzer.py           # PerformanceAnalyzer class
├── visualizer.py         # PerformanceVisualizer class
└── metrics/              # Metric calculation functions
    ├── profitability.py  # Return, CAGR, expectancy
    ├── risk.py           # Drawdown, volatility, VaR
    ├── risk_adjusted.py  # Sharpe, Sortino, Calmar, Omega
    ├── consistency.py    # Win rate, profit factor, R:R
    ├── operational.py    # Trade counts, durations
    ├── mean_reversion.py # MR-specific metrics, MRQS
    ├── trend_following.py # TF-specific metrics, TFQS
    └── advanced.py       # SQN, UPI, MRTC, composite scores
"""

# Re-export for backward compatibility
from strategytrader.performance import PerformanceAnalyzer, PerformanceVisualizer

__all__ = [
    'PerformanceAnalyzer',
    'PerformanceVisualizer',
]
