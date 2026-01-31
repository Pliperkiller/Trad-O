"""
Trend Following Metrics

Specialized metrics for trend following strategies:
- TFQS (Trend Following Quality Score)
- R-Multiples
- SQN (System Quality Number)
- Trend Following Optimization Target
"""

import numpy as np
import pandas as pd
from typing import Dict


def _sanitize(val, default=0.0):
    """Sanitize value to avoid NaN/Inf."""
    if val is None or np.isnan(val) or np.isinf(val):
        return default
    return float(val)


def trend_following_metrics(
    trades: pd.DataFrame,
    initial_capital: float,
    metrics: Dict
) -> Dict:
    """
    Trend Following Quality Score (TFQS) and optimization metric.

    Composite metric optimized for trend following strategies with:
    - Low win rate (30-45%)
    - High Risk:Reward (2-5+)
    - Few trades but big winners
    - Long and deep drawdowns
    - Fat positive tail distribution

    Components:
    - SQN (30%): System quality via R-multiples (Van Tharp)
    - Calmar Ratio (25%): CAGR / Max Drawdown
    - R-Expectancy (20%): Mathematical edge in R-multiples
    - Risk/Reward Ratio (15%): Bonus for high R:R
    - Recovery Factor (10%): Recovery capacity after drawdowns

    Args:
        trades: DataFrame with closed trades
        initial_capital: Initial capital amount
        metrics: Dictionary with previously calculated metrics

    Returns:
        Dictionary with trend following metrics
    """
    default_metrics = {
        'tfqs': 0.0,
        'tfqs_raw': 0.0,
        'tfqs_trade_penalty': 0.0,
        'trend_following_optimization_target': 0.0,
        'avg_r_multiple': 0.0,
    }

    try:
        total_trades = metrics.get('total_trades', 0) or 0
        win_rate = (metrics.get('win_rate_pct', 0) or 0) / 100
        total_return = metrics.get('total_return_pct', 0) or 0
        max_dd = abs(metrics.get('max_drawdown_pct', 100) or 100)
        recovery_factor = metrics.get('recovery_factor', 0) or 0
        rr_ratio = metrics.get('risk_reward_ratio', 0) or 0

        # Calculate R-multiples if there are trades
        avg_r_multiple = 0.0
        sqn = 0.0

        if len(trades) >= 5:
            pnl_values = trades['pnl'].values.astype(float)
            losers = pnl_values[pnl_values < 0]

            if len(losers) > 0:
                r_value = abs(np.mean(losers))
            else:
                r_value = initial_capital * 0.01

            if r_value > 0:
                r_multiples = pnl_values / r_value
                r_multiples = r_multiples[~np.isnan(r_multiples) & ~np.isinf(r_multiples)]

                if len(r_multiples) >= 5:
                    avg_r_multiple = float(np.mean(r_multiples))
                    r_std = float(np.std(r_multiples))

                    if r_std > 0:
                        sqn = float(np.sqrt(len(r_multiples)) * (avg_r_multiple / r_std))

        # 1. SQN COMPONENT (30%)
        sqn_score = min(sqn / 3.5, 1.5) if sqn > 0 else 0.0

        # 2. CALMAR RATIO COMPONENT (25%)
        calmar = (total_return / max_dd) if max_dd > 0 else 0.0
        calmar_score = min(calmar / 2.0, 1.5) if calmar > 0 else 0.0

        # 3. R-EXPECTANCY COMPONENT (20%)
        if avg_r_multiple > 0:
            r_exp_score = min(avg_r_multiple / 1.0, 1.5)
        else:
            r_exp_score = 0.0

        # 4. RISK/REWARD RATIO COMPONENT (15%)
        if rr_ratio >= 2.0:
            rr_score = min((rr_ratio - 1.0) / 2.0, 1.0)
        elif rr_ratio >= 1.0:
            rr_score = (rr_ratio - 1.0) / 2.0
        else:
            rr_score = 0.0

        # 5. RECOVERY FACTOR COMPONENT (10%)
        rf_score = min(max(recovery_factor, 0) / 3.0, 1.0)

        # 6. WIN RATE ADJUSTMENT
        if win_rate < 0.20:
            wr_penalty = 0.5
        elif win_rate > 0.70:
            wr_penalty = 0.8
        else:
            wr_penalty = 1.0

        # 7. TRADE PENALTY
        if total_trades < 5:
            tfqs_trade_penalty = 0.2
        elif total_trades < 10:
            tfqs_trade_penalty = 0.4 + (total_trades - 5) * 0.08
        elif total_trades < 20:
            tfqs_trade_penalty = 0.8 + (total_trades - 10) * 0.02
        else:
            tfqs_trade_penalty = 1.0

        # TFQS RAW SCORE
        tfqs_raw = (
            sqn_score * 0.30 +
            calmar_score * 0.25 +
            r_exp_score * 0.20 +
            rr_score * 0.15 +
            rf_score * 0.10
        )

        tfqs = tfqs_raw * tfqs_trade_penalty * wr_penalty

        # TREND FOLLOWING OPTIMIZATION TARGET
        max_allowed_dd = 40.0
        min_trades_required = 10

        if total_trades < min_trades_required:
            trend_following_optimization_target = 0.0
        elif max_dd > max_allowed_dd:
            trend_following_optimization_target = 0.0
        elif avg_r_multiple <= 0:
            trend_following_optimization_target = 0.0
        else:
            sqn_comp = min(sqn / 4.0, 1.0)
            calmar_comp = min(max(calmar, 0) / 2.5, 1.0)
            r_exp_comp = min(max(avg_r_multiple, 0) / 1.5, 1.0)
            rr_comp = min(max(rr_ratio - 1.0, 0) / 3.0, 1.0)
            dd_comp = max(1.0 - max_dd / max_allowed_dd, 0.0)

            trend_following_optimization_target = (
                0.30 * sqn_comp +
                0.25 * calmar_comp +
                0.20 * r_exp_comp +
                0.15 * rr_comp +
                0.10 * dd_comp
            )

        return {
            'tfqs': _sanitize(tfqs),
            'tfqs_raw': _sanitize(tfqs_raw),
            'tfqs_trade_penalty': _sanitize(tfqs_trade_penalty),
            'trend_following_optimization_target': _sanitize(trend_following_optimization_target),
            'avg_r_multiple': _sanitize(avg_r_multiple),
        }

    except Exception:
        return default_metrics
