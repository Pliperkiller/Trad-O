"""
Advanced Composite Metrics

Advanced metrics for strategy optimization:
- SQN (System Quality Number) - Van Tharp
- Ulcer Index & UPI (Martin Ratio)
- Lake Ratio
- Gain to Pain Ratio
- Weighted Composite Score
- MRTC Optimizer (for trailing callback strategies)
"""

import numpy as np
import pandas as pd
from typing import Dict


def _sanitize(val, default=0.0):
    """Sanitize value to avoid NaN/Inf."""
    if val is None or np.isnan(val) or np.isinf(val):
        return default
    return float(val)


def _normalize(value, min_val, max_val, invert=False):
    """Normalize a value to [0, 1]."""
    if value is None or np.isnan(value) or np.isinf(value):
        return 0.0
    normalized = (value - min_val) / (max_val - min_val) if max_val > min_val else 0.0
    normalized = max(0.0, min(1.0, normalized))
    return 1.0 - normalized if invert else normalized


def advanced_composite_metrics(
    equity_curve: pd.Series,
    returns: pd.Series,
    trades: pd.DataFrame,
    initial_capital: float,
    risk_free_rate: float,
    metrics: Dict
) -> Dict:
    """
    Advanced composite metrics for strategy optimization.

    Based on research from:
    - Van Tharp (SQN)
    - Peter Martin (UPI/Martin Ratio)
    - Keating & Shadwick (improved Omega Ratio)

    Args:
        equity_curve: Series with capital evolution
        returns: Series with periodic returns
        trades: DataFrame with closed trades
        initial_capital: Initial capital amount
        risk_free_rate: Annual risk-free rate
        metrics: Dictionary with previously calculated metrics

    Returns:
        Dictionary with advanced metrics
    """
    default_metrics = {
        'sqn': 0.0,
        'sqn_score': 'N/A',
        'ulcer_index': 0.0,
        'ulcer_performance_index': 0.0,
        'r_expectancy': 0.0,
        'r_multiple_mean': 0.0,
        'r_multiple_std': 0.0,
        'lake_ratio': 0.0,
        'gain_to_pain_ratio': 0.0,
        'weighted_composite_score': 0.0,
    }

    try:
        # 1. SYSTEM QUALITY NUMBER (SQN) - Van Tharp
        sqn = 0.0
        sqn_score = 'N/A'
        r_expectancy = 0.0
        r_multiple_mean = 0.0
        r_multiple_std = 0.0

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
                    r_multiple_mean = float(np.mean(r_multiples))
                    r_multiple_std = float(np.std(r_multiples))
                    r_expectancy = r_multiple_mean

                    if r_multiple_std > 0:
                        n_trades = len(r_multiples)
                        sqn = float(np.sqrt(n_trades) * (r_multiple_mean / r_multiple_std))

                        # Van Tharp classification
                        if sqn < 1.6:
                            sqn_score = 'Poor'
                        elif sqn < 2.0:
                            sqn_score = 'Below Average'
                        elif sqn < 2.5:
                            sqn_score = 'Average'
                        elif sqn < 3.0:
                            sqn_score = 'Good'
                        elif sqn < 5.0:
                            sqn_score = 'Excellent'
                        elif sqn < 7.0:
                            sqn_score = 'Superb'
                        else:
                            sqn_score = 'Holy Grail'

        # 2. ULCER INDEX & UPI
        ulcer_index = 0.0
        ulcer_performance_index = 0.0

        if len(equity_curve) > 1:
            rolling_max = equity_curve.expanding().max()
            drawdown_pct = ((equity_curve - rolling_max) / rolling_max * 100).fillna(0)
            squared_dd = drawdown_pct ** 2
            ulcer_index = float(np.sqrt(squared_dd.mean()))

            if ulcer_index > 0:
                total_return_pct = metrics.get('total_return_pct', 0)
                periods = len(equity_curve)
                rf_adjusted = (risk_free_rate / 252) * periods * 100
                excess_return = total_return_pct - rf_adjusted
                ulcer_performance_index = float(excess_return / ulcer_index)

        # 3. LAKE RATIO
        lake_ratio = 0.0

        if len(equity_curve) > 1:
            rolling_max = equity_curve.expanding().max()
            drawdown_pct = ((rolling_max - equity_curve) / rolling_max * 100).fillna(0)
            underwater_area = float(drawdown_pct.sum())
            total_return = abs(metrics.get('total_return_pct', 1))

            if total_return > 0:
                lake_ratio = float(underwater_area / (total_return * len(equity_curve)))

        # 4. GAIN TO PAIN RATIO
        gain_to_pain_ratio = 0.0

        if len(returns) > 0:
            gains = returns[returns > 0].sum()
            pains = abs(returns[returns < 0].sum())

            if pains > 0:
                gain_to_pain_ratio = float(gains / pains)
            elif gains > 0:
                gain_to_pain_ratio = 10.0

        # 5. WEIGHTED COMPOSITE SCORE
        weighted_composite_score = 0.0

        try:
            sqn_norm = _normalize(sqn, 0, 5)
            upi_norm = _normalize(ulcer_performance_index, -2, 3)
            sortino = metrics.get('sortino_ratio', 0) or 0
            sortino_norm = _normalize(sortino, -1, 3)

            pf = metrics.get('profit_factor', 0) or 0
            if pf == float('inf'):
                pf = 3.0
            pf_norm = _normalize(pf, 0, 3)

            wr = (metrics.get('win_rate_pct', 0) or 0) / 100
            if wr < 0.30:
                wr_norm = wr / 0.30 * 0.5
            elif wr > 0.85:
                wr_norm = 0.5 - (wr - 0.85) / 0.15 * 0.3
            elif wr > 0.75:
                wr_norm = 0.8 - (wr - 0.75) / 0.10 * 0.2
            else:
                wr_norm = 0.5 + (wr - 0.30) / 0.45 * 0.5
            wr_norm = max(0.0, min(1.0, wr_norm))

            rf = metrics.get('recovery_factor', 0) or 0
            rf_norm = _normalize(rf, 0, 5)

            total_trades = metrics.get('total_trades', 0) or 0
            if total_trades < 10:
                trade_multiplier = 0.3
            elif total_trades < 30:
                trade_multiplier = 0.5 + (total_trades - 10) * 0.025
            elif total_trades < 50:
                trade_multiplier = 0.75 + (total_trades - 30) * 0.0125
            else:
                trade_multiplier = 1.0

            raw_composite = (
                0.25 * sqn_norm +
                0.20 * upi_norm +
                0.20 * sortino_norm +
                0.15 * pf_norm +
                0.10 * wr_norm +
                0.10 * rf_norm
            )

            weighted_composite_score = float(raw_composite * trade_multiplier)

        except Exception:
            weighted_composite_score = 0.0

        return {
            'sqn': _sanitize(sqn),
            'sqn_score': sqn_score,
            'ulcer_index': _sanitize(ulcer_index),
            'ulcer_performance_index': _sanitize(ulcer_performance_index),
            'r_expectancy': _sanitize(r_expectancy),
            'r_multiple_mean': _sanitize(r_multiple_mean),
            'r_multiple_std': _sanitize(r_multiple_std),
            'lake_ratio': _sanitize(lake_ratio),
            'gain_to_pain_ratio': _sanitize(gain_to_pain_ratio),
            'weighted_composite_score': _sanitize(weighted_composite_score),
        }

    except Exception:
        return default_metrics


def mrtc_metric(
    trades: pd.DataFrame,
    initial_capital: float,
    metrics: Dict
) -> Dict:
    """
    MRTC Optimizer (MLRSI Trailing Callback Optimizer)

    Composite metric optimized for strategies with:
    - Partial take profit
    - Trailing stop with callback
    - Trend filters (MA)

    Distribution (based on literature):
    - Risk-Adjusted Return (25%): Sortino ratio
    - Drawdown Control (20%): Calmar-like penalty
    - Profit Factor (20%): Target 1.5-3.0
    - Trailing Effectiveness (15%): Additional gain from trailing
    - Win Rate Adjusted (10%): Optimal 55-75% for partial TP
    - Consistency (10%): Low deviation = repeatable results

    Args:
        trades: DataFrame with closed trades
        initial_capital: Initial capital amount
        metrics: Dictionary with previously calculated metrics

    Returns:
        Dictionary with MRTC metrics
    """
    default_result = {
        'mrtc_optimizer': 0.0,
        'mrtc_raw': 0.0,
        'mrtc_partial_tp_rate': 0.0,
        'mrtc_trailing_efficiency': 0.0,
        'mrtc_trade_penalty': 0.0,
    }

    try:
        if len(trades) < 3:
            return default_result

        total_return = metrics.get('total_return_pct', 0) or 0
        max_dd = abs(metrics.get('max_drawdown_pct', 100) or 100)
        win_rate = (metrics.get('win_rate_pct', 0) or 0) / 100
        profit_factor = metrics.get('profit_factor', 0) or 0
        total_trades = metrics.get('total_trades', 0) or 0
        sortino = metrics.get('sortino_ratio', 0) or 0

        # 1. RISK-ADJUSTED RETURN - Sortino (25%)
        sortino_score = min(max(sortino / 2.5, 0), 1.5)

        # 2. DRAWDOWN CONTROL (20%)
        if max_dd < 5:
            dd_score = 1.2
        elif max_dd < 10:
            dd_score = 1.0
        elif max_dd < 15:
            dd_score = 0.8 - (max_dd - 10) * 0.04
        elif max_dd < 20:
            dd_score = 0.6 - (max_dd - 15) * 0.06
        else:
            dd_score = max(0.3 - (max_dd - 20) * 0.03, 0.05)

        calmar = (total_return / max_dd) if max_dd > 0 else 0
        calmar_bonus = min(calmar / 3.0, 0.3)
        dd_score = min(dd_score + calmar_bonus, 1.5)

        # 3. PROFIT FACTOR (20%)
        if profit_factor == float('inf') or profit_factor > 10:
            pf_score = 0.8
        elif profit_factor > 4.0:
            pf_score = 1.0 - (profit_factor - 4.0) * 0.05
        elif profit_factor < 1.0:
            pf_score = profit_factor * 0.4
        elif profit_factor < 1.5:
            pf_score = 0.4 + (profit_factor - 1.0) * 0.6
        else:
            pf_score = 0.7 + (profit_factor - 1.5) * 0.2
        pf_score = min(pf_score, 1.3)

        # 4. TRAILING EFFECTIVENESS (15%)
        partial_tp_trades = 0
        trailing_stop_trades = 0
        trailing_pnl = 0.0
        partial_tp_rate = 0.0
        trailing_efficiency = 0.0

        if 'reason' in trades.columns:
            reasons = trades['reason'].astype(str).str.lower()
            partial_tp_trades = int(reasons.str.contains('partial').sum())
            trailing_stop_trades = int(reasons.str.contains('trailing').sum())

            total_with_partial = partial_tp_trades + trailing_stop_trades
            partial_tp_rate = total_with_partial / total_trades if total_trades > 0 else 0

            if 'pnl' in trades.columns:
                trailing_mask = reasons.str.contains('trailing')
                if trailing_mask.any():
                    trailing_pnl = float(trades.loc[trailing_mask, 'pnl'].sum())

        if trailing_stop_trades > 0:
            avg_trailing_pnl = trailing_pnl / trailing_stop_trades
            trailing_efficiency = avg_trailing_pnl / initial_capital * 100

            if trailing_efficiency > 1.0:
                trailing_score = min(0.8 + trailing_efficiency * 0.1, 1.4)
            elif trailing_efficiency > 0:
                trailing_score = 0.5 + trailing_efficiency * 0.3
            else:
                trailing_score = max(0.3 + trailing_efficiency * 0.1, 0.1)
        else:
            trailing_score = 0.4

        # 5. WIN RATE ADJUSTED (10%)
        if win_rate < 0.40:
            wr_score = win_rate * 1.25
        elif win_rate > 0.85:
            wr_score = 1.7 - win_rate
        elif win_rate > 0.75:
            wr_score = 1.0 - (win_rate - 0.75) * 1.0
        elif win_rate < 0.55:
            wr_score = 0.5 + (win_rate - 0.40) * 2.0
        else:
            wr_score = 0.8 + (win_rate - 0.55) * 1.0

        # 6. CONSISTENCY SCORE (10%)
        if 'return_pct' in trades.columns:
            returns_std = float(trades['return_pct'].std())
            if returns_std < 2:
                consistency_score = 1.0
            elif returns_std < 5:
                consistency_score = 1.0 - (returns_std - 2) * 0.2
            else:
                consistency_score = max(0.4 - (returns_std - 5) * 0.05, 0.1)
        else:
            consistency_score = 0.5

        # 7. TRADE PENALTY
        if total_trades < 10:
            trade_penalty = 0.3
        elif total_trades < 20:
            trade_penalty = 0.5 + (total_trades - 10) * 0.05
        elif total_trades < 40:
            trade_penalty = 1.0
        else:
            trade_penalty = 1.0 + min((total_trades - 40) * 0.005, 0.2)

        # FINAL SCORE
        raw_score = (
            sortino_score * 0.25 +
            dd_score * 0.20 +
            pf_score * 0.20 +
            trailing_score * 0.15 +
            wr_score * 0.10 +
            consistency_score * 0.10
        )

        mrtc_optimizer = raw_score * trade_penalty

        if np.isnan(mrtc_optimizer) or np.isinf(mrtc_optimizer):
            mrtc_optimizer = 0.0

        return {
            'mrtc_optimizer': float(mrtc_optimizer),
            'mrtc_raw': float(raw_score),
            'mrtc_partial_tp_rate': float(partial_tp_rate * 100),
            'mrtc_trailing_efficiency': float(trailing_efficiency),
            'mrtc_trade_penalty': float(trade_penalty),
        }

    except Exception:
        return default_result
