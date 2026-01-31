"""
Consistency Metrics

Metrics that measure trading consistency:
- Win Rate
- Win Rate Grouped (by position, for partial closes)
- Profit Factor
- Risk/Reward Ratio
- Recovery Factor
"""

import pandas as pd
from typing import Dict


def consistency_metrics(
    equity_curve: pd.Series,
    trades: pd.DataFrame,
    initial_capital: float
) -> Dict:
    """
    Calculate consistency metrics.

    Args:
        equity_curve: Series with capital evolution
        trades: DataFrame with closed trades
        initial_capital: Initial capital amount

    Returns:
        Dictionary with consistency metrics
    """
    if len(trades) == 0:
        return {
            'win_rate_pct': 0,
            'win_rate_grouped_pct': 0,
            'total_positions': 0,
            'profit_factor': 0,
            'risk_reward_ratio': 0,
            'recovery_factor': 0
        }

    # Win Rate (individual trades)
    winning_trades = len(trades[trades['pnl'] > 0])
    win_rate = (winning_trades / len(trades)) * 100

    # Win Rate Grouped (by position - groups partial closes together)
    win_rate_grouped, total_positions = _calculate_grouped_win_rate(trades)

    # Profit Factor
    gross_profit = trades[trades['pnl'] > 0]['pnl'].sum()
    gross_loss = abs(trades[trades['pnl'] < 0]['pnl'].sum())
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')

    # Risk/Reward Ratio
    avg_win = trades[trades['pnl'] > 0]['pnl'].mean() if winning_trades > 0 else 0
    avg_loss = abs(trades[trades['pnl'] < 0]['pnl'].mean()) if len(trades[trades['pnl'] < 0]) > 0 else 1
    rr_ratio = avg_win / avg_loss if avg_loss > 0 else 0

    # Recovery Factor
    net_profit = equity_curve.iloc[-1] - initial_capital
    rolling_max = equity_curve.expanding().max()
    drawdown = rolling_max - equity_curve
    max_dd_value = drawdown.max()
    recovery_factor = net_profit / max_dd_value if max_dd_value > 0 else 0

    return {
        'win_rate_pct': win_rate,
        'win_rate_grouped_pct': win_rate_grouped,
        'total_positions': total_positions,
        'profit_factor': profit_factor,
        'risk_reward_ratio': rr_ratio,
        'recovery_factor': recovery_factor
    }


def _calculate_grouped_win_rate(trades: pd.DataFrame) -> tuple:
    """
    Calculate win rate grouping partial closes by position.

    Trades with the same group_id are consolidated into a single position.
    The position is considered a WIN if the total P&L of all its trades is positive.

    Args:
        trades: DataFrame with closed trades

    Returns:
        Tuple of (win_rate_grouped_pct, total_positions)
    """
    if len(trades) == 0:
        return 0.0, 0

    # Check if group_id column exists
    has_group_id = 'group_id' in trades.columns

    if not has_group_id:
        # No grouping possible, fall back to individual win rate
        winning = len(trades[trades['pnl'] > 0])
        total = len(trades)
        return (winning / total) * 100 if total > 0 else 0.0, total

    # Separate trades with and without group_id
    grouped_trades = trades[trades['group_id'].notna()]
    individual_trades = trades[trades['group_id'].isna()]

    # Calculate P&L per group
    if len(grouped_trades) > 0:
        group_pnl = grouped_trades.groupby('group_id')['pnl'].sum()
        winning_groups = (group_pnl > 0).sum()
        total_groups = len(group_pnl)
    else:
        winning_groups = 0
        total_groups = 0

    # Count individual trades (not part of any group)
    if len(individual_trades) > 0:
        winning_individual = len(individual_trades[individual_trades['pnl'] > 0])
        total_individual = len(individual_trades)
    else:
        winning_individual = 0
        total_individual = 0

    # Total positions = groups + individual trades
    total_positions = total_groups + total_individual
    total_winning = winning_groups + winning_individual

    win_rate_grouped = (total_winning / total_positions) * 100 if total_positions > 0 else 0.0

    return win_rate_grouped, total_positions
