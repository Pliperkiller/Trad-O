"""
Risk Metrics

Metrics related to strategy risk:
- Maximum Drawdown (percentage and duration)
- Annualized Volatility
- Value at Risk (VaR) 95%
- Conditional Value at Risk (CVaR) 95%
"""

import numpy as np
import pandas as pd
from typing import Dict


def risk_metrics(
    equity_curve: pd.Series,
    returns: pd.Series
) -> Dict:
    """
    Calculate risk metrics.

    Args:
        equity_curve: Series with capital evolution
        returns: Series with periodic returns

    Returns:
        Dictionary with risk metrics
    """
    # Maximum Drawdown
    rolling_max = equity_curve.expanding().max()
    drawdown = (equity_curve - rolling_max) / rolling_max * 100
    max_drawdown = drawdown.min()

    # Drawdown Duration
    is_drawdown = drawdown < 0
    drawdown_periods = []
    current_dd_length = 0

    for is_dd in is_drawdown:
        if is_dd:
            current_dd_length += 1
        else:
            if current_dd_length > 0:
                drawdown_periods.append(current_dd_length)
            current_dd_length = 0

    max_drawdown_duration = max(drawdown_periods) if drawdown_periods else 0

    # Annualized Volatility
    if len(returns) > 0:
        volatility = returns.std() * np.sqrt(252) * 100
    else:
        volatility = 0

    # Value at Risk (95%)
    if len(returns) > 0:
        var_95 = np.percentile(returns, 5) * equity_curve.iloc[-1]
    else:
        var_95 = 0

    # Conditional Value at Risk (CVaR)
    if len(returns) > 0:
        cvar_95 = returns[returns <= np.percentile(returns, 5)].mean() * equity_curve.iloc[-1]
    else:
        cvar_95 = 0

    return {
        'max_drawdown_pct': max_drawdown,
        'max_drawdown_duration': max_drawdown_duration,
        'volatility_pct': volatility,
        'value_at_risk_95': var_95,
        'conditional_var_95': cvar_95
    }
