"""
Profitability Metrics

Metrics related to strategy profitability:
- Total return percentage
- CAGR (Compound Annual Growth Rate)
- Expectancy
- Final capital and total PnL
"""

import pandas as pd
from typing import Dict


def profitability_metrics(
    equity_curve: pd.Series,
    trades: pd.DataFrame,
    initial_capital: float
) -> Dict:
    """
    Calculate profitability metrics.

    Args:
        equity_curve: Series with capital evolution
        trades: DataFrame with closed trades
        initial_capital: Initial capital amount

    Returns:
        Dictionary with profitability metrics
    """
    final_capital = equity_curve.iloc[-1]
    total_return = ((final_capital - initial_capital) / initial_capital) * 100

    # Calculate CAGR
    if len(trades) > 0:
        days = (trades['exit_time'].max() - trades['entry_time'].min()).days
        years = days / 365.25
        if years > 0:
            cagr = (((final_capital / initial_capital) ** (1 / years)) - 1) * 100
        else:
            cagr = 0
    else:
        cagr = 0

    # Expectancy
    if len(trades) > 0:
        win_rate = len(trades[trades['pnl'] > 0]) / len(trades)
        avg_win = trades[trades['pnl'] > 0]['pnl'].mean() if len(trades[trades['pnl'] > 0]) > 0 else 0
        avg_loss = abs(trades[trades['pnl'] < 0]['pnl'].mean()) if len(trades[trades['pnl'] < 0]) > 0 else 0
        expectancy = (win_rate * avg_win) - ((1 - win_rate) * avg_loss)
    else:
        expectancy = 0

    return {
        'total_return_pct': total_return,
        'cagr_pct': cagr,
        'expectancy': expectancy,
        'final_capital': final_capital,
        'total_pnl': final_capital - initial_capital
    }
