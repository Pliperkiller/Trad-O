"""
Operational Metrics

Metrics related to trading operations:
- Total trades count
- Winning/Losing trades count
- Average trade duration
- Consecutive wins/losses streaks
"""

import pandas as pd
from typing import Dict


def operational_metrics(trades: pd.DataFrame) -> Dict:
    """
    Calculate operational metrics.

    Args:
        trades: DataFrame with closed trades

    Returns:
        Dictionary with operational metrics
    """
    if len(trades) == 0:
        return {
            'total_trades': 0,
            'winning_trades': 0,
            'losing_trades': 0,
            'avg_trade_duration_hours': 0,
            'max_consecutive_wins': 0,
            'max_consecutive_losses': 0
        }

    total_trades = len(trades)
    winning_trades = len(trades[trades['pnl'] > 0])
    losing_trades = len(trades[trades['pnl'] < 0])

    # Average duration
    trades = trades.copy()
    trades['duration'] = (trades['exit_time'] - trades['entry_time']).dt.total_seconds() / 3600
    avg_duration = trades['duration'].mean()

    # Consecutive streaks
    wins = (trades['pnl'] > 0).astype(int)

    max_consecutive_wins = 0
    max_consecutive_losses = 0
    current_wins = 0
    current_losses = 0

    for win in wins:
        if win == 1:
            current_wins += 1
            current_losses = 0
            max_consecutive_wins = max(max_consecutive_wins, current_wins)
        else:
            current_losses += 1
            current_wins = 0
            max_consecutive_losses = max(max_consecutive_losses, current_losses)

    return {
        'total_trades': total_trades,
        'winning_trades': winning_trades,
        'losing_trades': losing_trades,
        'avg_trade_duration_hours': avg_duration,
        'max_consecutive_wins': max_consecutive_wins,
        'max_consecutive_losses': max_consecutive_losses
    }
