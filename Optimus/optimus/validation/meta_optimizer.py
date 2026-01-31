"""
Meta-optimización de ventanas de walk-forward.
"""

import pandas as pd
import numpy as np
from typing import Type, Dict, Any, List, Tuple, Optional
from itertools import product
from concurrent.futures import ProcessPoolExecutor, as_completed
import sys

sys.path.insert(0, '/home/denryoku/code/Trad-O/Trad-loop/StrategyTrader')


def meta_optimize_windows(
    df_ohlcv: pd.DataFrame,
    strategy_class: Type,
    strategy_params: Dict[str, Any],
    is_years_range: List[float] = [1.0, 1.5, 2.0, 2.5],
    oos_months_range: List[int] = [3, 6, 9, 12],
    objective: str = 'consistency',
    n_jobs: int = 4,
    verbose: bool = True
) -> Tuple[Dict, pd.DataFrame]:
    """
    Meta-optimiza parámetros de walk-forward (IS years, OOS months).

    Encuentra la combinación de ventana IS y frecuencia de reoptimización
    que maximiza la consistencia OOS.

    Args:
        df_ohlcv: DataFrame con datos OHLCV
        strategy_class: Clase de estrategia
        strategy_params: Parámetros de la estrategia
        is_years_range: Lista de años IS a probar
        oos_months_range: Lista de meses OOS a probar
        objective: 'consistency', 'total_pnl', 'sharpe'
        n_jobs: Número de workers paralelos
        verbose: Mostrar progreso

    Returns:
        Tuple (mejores_parámetros, DataFrame_resultados)
    """
    from .walk_forward import walk_forward_validation

    combinations = list(product(is_years_range, oos_months_range))
    results = []

    if verbose:
        print(f"Meta-optimización: {len(combinations)} combinaciones")
        print(f"IS years: {is_years_range}")
        print(f"OOS months: {oos_months_range}")
        print("-" * 50)

    for is_years, oos_months in combinations:
        try:
            if verbose:
                print(f"  Probando IS={is_years}y, OOS={oos_months}m...")

            wf_result = walk_forward_validation(
                df_ohlcv,
                strategy_class,
                strategy_params,
                is_years=is_years,
                oos_months=oos_months,
                verbose=False
            )

            if wf_result.summary:
                row = {
                    'is_years': is_years,
                    'oos_months': oos_months,
                    'consistency': wf_result.consistency,
                    'total_pnl': wf_result.total_pnl,
                    'total_trades': wf_result.total_trades,
                    'n_periods': wf_result.summary.get('n_periods', 0),
                    'avg_win_rate': wf_result.summary.get('avg_win_rate', 0),
                    'avg_profit_factor': wf_result.summary.get('avg_profit_factor', 0),
                }
                results.append(row)

                if verbose:
                    print(f"    → Consistencia: {wf_result.consistency:.1f}%, "
                          f"PnL: {wf_result.total_pnl:.2f}")

        except Exception as e:
            if verbose:
                print(f"    → Error: {e}")

    df_results = pd.DataFrame(results)

    if df_results.empty:
        return {}, df_results

    # Ordenar por objetivo
    if objective == 'consistency':
        df_results = df_results.sort_values('consistency', ascending=False)
    elif objective == 'total_pnl':
        df_results = df_results.sort_values('total_pnl', ascending=False)
    else:
        df_results = df_results.sort_values(objective, ascending=False)

    df_results = df_results.reset_index(drop=True)

    best = df_results.iloc[0]
    best_params = {
        'is_years': best['is_years'],
        'oos_months': int(best['oos_months']),
        'consistency': best['consistency'],
        'total_pnl': best['total_pnl'],
    }

    if verbose:
        print("\n" + "=" * 50)
        print("MEJOR CONFIGURACIÓN:")
        print(f"  IS: {best_params['is_years']} años")
        print(f"  OOS: {best_params['oos_months']} meses")
        print(f"  Consistencia: {best_params['consistency']:.1f}%")
        print(f"  PnL Total: {best_params['total_pnl']:.2f}")

    return best_params, df_results


def expanding_walk_forward(
    df_ohlcv: pd.DataFrame,
    strategy_class: Type,
    strategy_params: Dict[str, Any],
    initial_is_years: float = 2.0,
    oos_months: int = 6,
    verbose: bool = True
) -> Dict:
    """
    Walk-forward con ventana IS expandible (no rolling).

    A diferencia del rolling WF donde IS es fijo, aquí IS crece
    en cada período incorporando datos históricos.

    Args:
        df_ohlcv: DataFrame OHLCV
        strategy_class: Clase de estrategia
        strategy_params: Parámetros de estrategia
        initial_is_years: Años iniciales de IS
        oos_months: Meses de OOS
        verbose: Mostrar progreso

    Returns:
        Dict con resultados
    """
    from strategytrader.strategy.base import StrategyConfig

    if not isinstance(df_ohlcv.index, pd.DatetimeIndex):
        if 'timestamp' in df_ohlcv.columns:
            df_ohlcv = df_ohlcv.set_index('timestamp')

    start_date = df_ohlcv.index.min()
    end_date = df_ohlcv.index.max()

    initial_is_days = int(initial_is_years * 365)
    oos_days = oos_months * 30

    periods = []
    is_end = start_date + pd.Timedelta(days=initial_is_days)

    if verbose:
        print(f"Expanding Walk-Forward")
        print(f"  IS inicial: {initial_is_years} años")
        print(f"  OOS: {oos_months} meses")
        print("-" * 50)

    period_num = 1

    while True:
        oos_start = is_end
        oos_end = oos_start + pd.Timedelta(days=oos_days)

        if oos_end > end_date:
            break

        # IS crece desde el inicio (expanding)
        df_is = df_ohlcv[(df_ohlcv.index >= start_date) & (df_ohlcv.index < is_end)]
        df_oos = df_ohlcv[(df_ohlcv.index >= oos_start) & (df_ohlcv.index < oos_end)]

        if len(df_is) < 100 or len(df_oos) < 10:
            is_end = oos_end
            period_num += 1
            continue

        try:
            # Backtest en OOS
            df_backtest = df_oos.reset_index()
            if 'index' in df_backtest.columns:
                df_backtest.rename(columns={'index': 'timestamp'}, inplace=True)

            config = StrategyConfig(
                initial_capital=10000.0,
                commission=0.001,
                position_size=0.95,
                allow_short=strategy_params.get('allow_short', False)
            )

            strategy = strategy_class(config, **strategy_params)
            strategy.load_data(df_backtest)
            strategy.backtest()
            metrics = strategy.get_performance_metrics()

            periods.append({
                'period': period_num,
                'is_days': (is_end - start_date).days,
                'oos_start': oos_start,
                'oos_end': oos_end,
                'oos_trades': metrics['total_trades'],
                'oos_win_rate': metrics['win_rate'],
                'oos_pnl': metrics['total_pnl'],
            })

            if verbose:
                print(f"  P{period_num}: IS={periods[-1]['is_days']}d, "
                      f"OOS {oos_start.date()}, "
                      f"PnL={metrics['total_pnl']:.2f}")

        except Exception as e:
            if verbose:
                print(f"  P{period_num}: Error - {e}")

        is_end = oos_end
        period_num += 1

    if not periods:
        return {'periods': [], 'summary': {}}

    df_periods = pd.DataFrame(periods)
    profitable = (df_periods['oos_pnl'] > 0).sum()

    summary = {
        'n_periods': len(periods),
        'consistency': (profitable / len(periods)) * 100,
        'total_pnl': df_periods['oos_pnl'].sum(),
        'avg_win_rate': df_periods['oos_win_rate'].mean(),
        'total_trades': df_periods['oos_trades'].sum(),
    }

    if verbose:
        print("-" * 50)
        print(f"Consistencia: {summary['consistency']:.1f}%")
        print(f"PnL Total: {summary['total_pnl']:.2f}")

    return {
        'periods': periods,
        'summary': summary,
        'dataframe': df_periods
    }


def compare_rolling_vs_expanding(
    df_ohlcv: pd.DataFrame,
    strategy_class: Type,
    strategy_params: Dict[str, Any],
    is_years: float = 2.0,
    oos_months: int = 6
) -> Dict:
    """
    Compara walk-forward rolling vs expanding.

    Args:
        df_ohlcv: DataFrame OHLCV
        strategy_class: Clase de estrategia
        strategy_params: Parámetros
        is_years: Años de IS
        oos_months: Meses de OOS

    Returns:
        Dict con comparación
    """
    from .walk_forward import walk_forward_validation

    print("=== ROLLING WALK-FORWARD ===")
    rolling_result = walk_forward_validation(
        df_ohlcv, strategy_class, strategy_params,
        is_years=is_years, oos_months=oos_months, verbose=True
    )

    print("\n=== EXPANDING WALK-FORWARD ===")
    expanding_result = expanding_walk_forward(
        df_ohlcv, strategy_class, strategy_params,
        initial_is_years=is_years, oos_months=oos_months, verbose=True
    )

    comparison = {
        'rolling': {
            'consistency': rolling_result.consistency,
            'total_pnl': rolling_result.total_pnl,
            'total_trades': rolling_result.total_trades,
        },
        'expanding': {
            'consistency': expanding_result['summary'].get('consistency', 0),
            'total_pnl': expanding_result['summary'].get('total_pnl', 0),
            'total_trades': expanding_result['summary'].get('total_trades', 0),
        }
    }

    print("\n=== COMPARACIÓN ===")
    print(f"                  Rolling    Expanding")
    print(f"Consistencia:     {comparison['rolling']['consistency']:>6.1f}%   {comparison['expanding']['consistency']:>6.1f}%")
    print(f"PnL Total:        {comparison['rolling']['total_pnl']:>8.2f}   {comparison['expanding']['total_pnl']:>8.2f}")
    print(f"Total Trades:     {comparison['rolling']['total_trades']:>8d}   {comparison['expanding']['total_trades']:>8d}")

    return comparison
