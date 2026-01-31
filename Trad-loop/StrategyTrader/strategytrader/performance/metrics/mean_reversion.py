"""
Mean Reversion Metrics

Specialized metrics for mean reversion strategies:
- Adjusted Profit Factor
- Expectancy per Trade
- Omega Ratio (threshold=0)
- Mean Reversion Score
- Mean Reversion Optimization Target
- MRQS (Mean Reversion Quality Score)
"""

import numpy as np
import pandas as pd
from typing import Dict


def _sanitize(val, default=0.0):
    """Sanitize value to avoid NaN/Inf."""
    if val is None or np.isnan(val) or np.isinf(val):
        return default
    return float(val)


def mean_reversion_metrics(
    equity_curve: pd.Series,
    trades: pd.DataFrame,
    initial_capital: float
) -> Dict:
    """
    Calculate mean reversion specialized metrics.

    These metrics are optimized for strategies that generate
    many trades with small profits and few large losses.

    Args:
        equity_curve: Series with capital evolution
        trades: DataFrame with closed trades
        initial_capital: Initial capital amount

    Returns:
        Dictionary with mean reversion metrics
    """
    default_metrics = {
        'adjusted_profit_factor': 0.0,
        'expectancy_per_trade': 0.0,
        'omega_ratio_zero': 0.0,
        'mean_reversion_score': 0.0,
        'mean_reversion_optimization_target': 0.0,
        'worst_trade_pct': 0.0
    }

    if len(trades) == 0:
        return default_metrics

    try:
        # Get returns as numpy array
        if 'return_pct' in trades.columns:
            trade_returns = np.array(trades['return_pct'].values, dtype=float)
        else:
            if initial_capital > 0:
                trade_returns = np.array(trades['pnl'].values, dtype=float) / initial_capital * 100
            else:
                return default_metrics

        # Filter NaN and Inf
        trade_returns = trade_returns[~np.isnan(trade_returns) & ~np.isinf(trade_returns)]

        if len(trade_returns) == 0:
            return default_metrics

        num_trades = len(trade_returns)

        # --- Adjusted Profit Factor ---
        gains = float(np.sum(trade_returns[trade_returns > 0]))
        losses = float(np.abs(np.sum(trade_returns[trade_returns < 0])))

        if losses > 0:
            base_pf = gains / losses
        else:
            base_pf = 10.0 if gains > 0 else 0.0

        # Consistency bonus
        consistency_bonus = min(num_trades / 200.0, 1.2)
        adjusted_profit_factor = base_pf * consistency_bonus

        # --- Expectancy per Trade ---
        winners = trade_returns[trade_returns > 0]
        losers = trade_returns[trade_returns < 0]

        win_rate = len(winners) / num_trades if num_trades > 0 else 0.0
        avg_win = float(np.mean(winners)) if len(winners) > 0 else 0.0
        avg_loss = float(np.abs(np.mean(losers))) if len(losers) > 0 else 0.0

        expectancy_per_trade = (win_rate * avg_win) - ((1.0 - win_rate) * avg_loss)

        # --- Omega Ratio (threshold=0) ---
        omega_gains = float(np.sum(trade_returns[trade_returns > 0]))
        omega_losses = float(np.abs(np.sum(trade_returns[trade_returns <= 0])))

        if omega_losses > 0:
            omega_ratio_zero = omega_gains / omega_losses
        else:
            omega_ratio_zero = 10.0 if omega_gains > 0 else 0.0

        # --- Worst Trade ---
        worst_trade_pct = float(np.abs(np.min(trade_returns))) if len(trade_returns) > 0 else 0.0

        # --- Recovery Factor ---
        equity_start = float(equity_curve.iloc[0])
        equity_end = float(equity_curve.iloc[-1])

        if equity_start > 0:
            total_return = (equity_end / equity_start) - 1.0
        else:
            total_return = 0.0

        # Calculate max drawdown safely
        equity_cummax = equity_curve.cummax()
        equity_cummax_safe = equity_cummax.replace(0, np.nan)
        drawdown_series = (equity_curve / equity_cummax_safe) - 1.0
        drawdown_series = drawdown_series.fillna(0)
        max_dd = float(np.abs(drawdown_series.min()))

        if max_dd > 0 and not np.isnan(max_dd) and not np.isinf(max_dd):
            recovery_factor_mr = total_return / max_dd
        else:
            recovery_factor_mr = 0.0

        # --- Mean Reversion Score ---
        win_rate_component = 0.5 * min(win_rate / 0.65, 1.0)
        if base_pf > 0 and base_pf < 100:
            pf_component = 0.5 * min(max(base_pf - 1.0, 0) / 0.8, 1.0)
        else:
            pf_component = 0.5 if base_pf >= 100 else 0.0

        consistency_score = win_rate_component + pf_component

        dd_risk_component = 0.5 * max(1.0 - max_dd / 0.30, 0.0) if max_dd < 10 else 0.0
        worst_trade_component = 0.5 * max(1.0 - worst_trade_pct / 10.0, 0.0)
        risk_score = dd_risk_component + worst_trade_component

        volume_score = min(np.log10(max(num_trades, 1)) / np.log10(300), 1.0)
        return_score = max(min(total_return / 0.50, 1.0), 0.0)

        mean_reversion_score = (
            0.30 * consistency_score +
            0.25 * risk_score +
            0.25 * return_score +
            0.20 * volume_score
        )

        # --- Mean Reversion Optimization Target ---
        min_trades_required = 50
        max_allowed_dd = 0.35

        if num_trades < min_trades_required:
            mean_reversion_optimization_target = 0.0
        elif max_dd > max_allowed_dd:
            mean_reversion_optimization_target = 0.0
        elif expectancy_per_trade <= 0:
            mean_reversion_optimization_target = 0.0
        else:
            omega_component = min(omega_ratio_zero / 2.0, 1.0)
            recovery_component = min(max(recovery_factor_mr, 0) / 3.0, 1.0)
            expectancy_component = min(max(expectancy_per_trade, 0) / 2.0, 1.0)
            dd_component = max(1.0 - max_dd / max_allowed_dd, 0.0)

            mean_reversion_optimization_target = (
                0.30 * omega_component +
                0.25 * recovery_component +
                0.25 * expectancy_component +
                0.20 * dd_component
            )

        return {
            'adjusted_profit_factor': _sanitize(adjusted_profit_factor),
            'expectancy_per_trade': _sanitize(expectancy_per_trade),
            'omega_ratio_zero': _sanitize(omega_ratio_zero),
            'mean_reversion_score': _sanitize(mean_reversion_score),
            'mean_reversion_optimization_target': _sanitize(mean_reversion_optimization_target),
            'worst_trade_pct': _sanitize(worst_trade_pct)
        }

    except Exception:
        return default_metrics


def mrqs_metric(
    trades: pd.DataFrame,
    initial_capital: float,
    metrics: Dict
) -> Dict:
    """
    Mean Reversion Quality Score (MRQS)

    Composite metric optimized for mean reversion strategies
    in high volatility markets like Bitcoin futures.

    Components:
    - Sortino Ratio (40%): Penalizes negative volatility
    - Calmar Ratio (25%): Return / Max Drawdown
    - Win Rate adjusted (15%): Penalizes suspiciously high WR (>85%)
    - Profit Factor (10%): With cap to avoid outliers
    - Expectancy (10%): Validates real mathematical edge

    Penalties:
    - Few trades (<30): Reduces score significantly
    - Very high WR (>85%): Indicates probable overfitting

    Args:
        trades: DataFrame with closed trades
        initial_capital: Initial capital amount
        metrics: Dictionary with previously calculated metrics

    Returns:
        Dictionary with MRQS metrics
    """
    try:
        sortino = metrics.get('sortino_ratio', 0) or 0
        total_return = metrics.get('total_return_pct', 0) or 0
        max_dd = abs(metrics.get('max_drawdown_pct', 100) or 100)
        win_rate = (metrics.get('win_rate_pct', 0) or 0) / 100
        profit_factor = metrics.get('profit_factor', 0) or 0
        total_trades = metrics.get('total_trades', 0) or 0

        # Get avg_win and avg_loss from trades
        if len(trades) > 0:
            winners = trades[trades['pnl'] > 0]
            losers = trades[trades['pnl'] < 0]

            if 'return_pct' in trades.columns:
                avg_win = float(winners['return_pct'].mean()) if len(winners) > 0 else 0
                avg_loss = abs(float(losers['return_pct'].mean())) if len(losers) > 0 else 1
            else:
                avg_win = float(winners['pnl'].mean()) / initial_capital * 100 if len(winners) > 0 else 0
                avg_loss = abs(float(losers['pnl'].mean())) / initial_capital * 100 if len(losers) > 0 else 1
        else:
            avg_win = 0
            avg_loss = 1

        # 1. Sortino Score (40%)
        sortino_score = min(sortino / 2.0, 1.5)

        # 2. Calmar Score (25%)
        calmar = (total_return / max_dd) if max_dd > 0 else 0
        calmar_score = min(calmar / 1.5, 1.5)

        # 3. Win Rate adjusted (15%)
        if win_rate < 0.35:
            wr_score = win_rate * 2
        elif win_rate > 0.85:
            wr_score = 1.7 - win_rate
        else:
            wr_score = 0.7 + (win_rate - 0.35)

        # 4. Profit Factor with cap (10%)
        if profit_factor == float('inf') or profit_factor > 10:
            pf_score = 1.0
        else:
            pf_score = min(profit_factor / 2.0, 1.0)

        # 5. Expectancy adjusted (10%)
        expectancy = (win_rate * avg_win) - ((1 - win_rate) * avg_loss)
        exp_score = min(max(expectancy / 2.0, -0.5), 1.0)

        # 6. Penalty for few trades
        if total_trades < 15:
            trade_penalty = 0.3
        elif total_trades < 30:
            trade_penalty = 0.6 + (total_trades - 15) * 0.027
        else:
            trade_penalty = 1.0

        # Final weighted score
        raw_score = (
            sortino_score * 0.40 +
            calmar_score * 0.25 +
            wr_score * 0.15 +
            pf_score * 0.10 +
            exp_score * 0.10
        )

        mrqs = raw_score * trade_penalty

        if np.isnan(mrqs) or np.isinf(mrqs):
            mrqs = 0.0

        return {
            'mrqs': float(mrqs),
            'mrqs_raw': float(raw_score),
            'mrqs_trade_penalty': float(trade_penalty)
        }

    except Exception:
        return {
            'mrqs': 0.0,
            'mrqs_raw': 0.0,
            'mrqs_trade_penalty': 0.0
        }
