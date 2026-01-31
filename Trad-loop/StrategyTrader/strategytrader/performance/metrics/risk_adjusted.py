"""
Risk-Adjusted Metrics

Metrics that measure return relative to risk:
- Sharpe Ratio
- Sortino Ratio
- Calmar Ratio
- Omega Ratio
"""

import numpy as np
import pandas as pd
from typing import Dict


def risk_adjusted_metrics(
    equity_curve: pd.Series,
    returns: pd.Series,
    initial_capital: float,
    risk_free_rate: float = 0.02
) -> Dict:
    """
    Calculate risk-adjusted metrics.

    Args:
        equity_curve: Series with capital evolution
        returns: Series with periodic returns
        initial_capital: Initial capital amount
        risk_free_rate: Annual risk-free rate (default 2%)

    Returns:
        Dictionary with risk-adjusted metrics
    """
    if len(returns) == 0:
        return {
            'sharpe_ratio': 0,
            'sortino_ratio': 0,
            'calmar_ratio': 0,
            'omega_ratio': 0
        }

    # Sharpe Ratio
    excess_returns = returns - (risk_free_rate / 252)
    sharpe = (excess_returns.mean() / excess_returns.std()) * np.sqrt(252) if excess_returns.std() > 0 else 0

    # Sortino Ratio
    downside_returns = returns[returns < 0]
    downside_std = downside_returns.std() if len(downside_returns) > 0 else 0.0001
    sortino = (excess_returns.mean() / downside_std) * np.sqrt(252) if downside_std > 0 else 0

    # Calmar Ratio
    rolling_max = equity_curve.expanding().max()
    drawdown = (equity_curve - rolling_max) / rolling_max * 100
    max_dd = abs(drawdown.min())

    days = len(equity_curve)
    years = days / 252
    if years > 0:
        cagr = (((equity_curve.iloc[-1] / initial_capital) ** (1 / years)) - 1) * 100
        calmar = cagr / max_dd if max_dd > 0 else 0
    else:
        calmar = 0

    # Omega Ratio
    threshold = risk_free_rate / 252
    gains = returns[returns > threshold] - threshold
    losses = threshold - returns[returns < threshold]
    omega = gains.sum() / losses.sum() if losses.sum() > 0 else 0

    return {
        'sharpe_ratio': sharpe,
        'sortino_ratio': sortino,
        'calmar_ratio': calmar,
        'omega_ratio': omega
    }
