"""
Walk-Forward Validation para estrategias de trading.
"""

import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from typing import Type, Dict, Any, Optional, List
from datetime import datetime
import sys

# Agregar path de StrategyTrader para imports
sys.path.insert(0, '/home/denryoku/code/Trad-O/Trad-loop/StrategyTrader')


@dataclass
class WalkForwardResult:
    """Resultado de Walk-Forward validation."""
    periods: List[Dict]
    summary: Dict
    consistency: float
    total_trades: int
    total_pnl: float

    def to_dataframe(self) -> pd.DataFrame:
        """Convierte períodos a DataFrame."""
        return pd.DataFrame(self.periods)


def walk_forward_validation(
    df_ohlcv: pd.DataFrame,
    strategy_class: Type,
    strategy_params: Dict[str, Any],
    is_years: float = 2.0,
    oos_months: int = 6,
    initial_capital: float = 10000.0,
    taker_fee: float = 0.1,
    symbol: str = "BTC/USDT",
    timeframe: str = "15m",
    verbose: bool = True
) -> WalkForwardResult:
    """
    Ejecuta Walk-Forward validation de una estrategia.

    Args:
        df_ohlcv: DataFrame con datos OHLCV (índice datetime)
        strategy_class: Clase de estrategia de StrategyTrader
        strategy_params: Parámetros de la estrategia
        is_years: Años de datos para In-Sample
        oos_months: Meses de datos para Out-of-Sample
        initial_capital: Capital inicial para backtest
        taker_fee: Fee para market orders (%)
        symbol: Par de trading
        timeframe: Timeframe de los datos
        verbose: Mostrar progreso

    Returns:
        WalkForwardResult con métricas por período y resumen
    """
    from strategytrader.strategy.base import StrategyConfig

    # Asegurar índice datetime
    if not isinstance(df_ohlcv.index, pd.DatetimeIndex):
        if 'timestamp' in df_ohlcv.columns:
            df_ohlcv = df_ohlcv.set_index('timestamp')
        else:
            raise ValueError("DataFrame debe tener índice datetime")

    # Parámetros temporales
    is_days = int(is_years * 365)
    oos_days = oos_months * 30

    start_date = df_ohlcv.index.min()
    end_date = df_ohlcv.index.max()

    periods = []
    current_start = start_date

    if verbose:
        print(f"Walk-Forward Validation")
        print(f"  IS: {is_years} años, OOS: {oos_months} meses")
        print(f"  Rango: {start_date.date()} a {end_date.date()}")
        print("-" * 50)

    period_num = 1

    while True:
        # Definir ventanas IS y OOS
        is_start = current_start
        is_end = is_start + pd.Timedelta(days=is_days)
        oos_start = is_end
        oos_end = oos_start + pd.Timedelta(days=oos_days)

        # Verificar que hay suficientes datos
        if oos_end > end_date:
            if verbose:
                print(f"  Período {period_num}: datos insuficientes, terminando")
            break

        # Extraer datos
        df_is = df_ohlcv[(df_ohlcv.index >= is_start) & (df_ohlcv.index < is_end)]
        df_oos = df_ohlcv[(df_ohlcv.index >= oos_start) & (df_ohlcv.index < oos_end)]

        if len(df_is) < 100 or len(df_oos) < 10:
            current_start = oos_start
            period_num += 1
            continue

        # Ejecutar backtest en OOS
        try:
            metrics = _run_backtest(
                df_oos,
                strategy_class,
                strategy_params,
                initial_capital,
                taker_fee,
                symbol,
                timeframe
            )

            # Calcular PnL total desde capital final - inicial
            total_pnl = metrics.get('final_capital', initial_capital) - initial_capital

            period_result = {
                'period': period_num,
                'is_start': is_start,
                'is_end': is_end,
                'oos_start': oos_start,
                'oos_end': oos_end,
                'oos_trades': metrics.get('total_trades', 0),
                'oos_win_rate': metrics.get('win_rate_pct', 0),
                'oos_pnl': total_pnl,
                'oos_return_pct': metrics.get('total_return_pct', 0),
                'oos_profit_factor': metrics.get('profit_factor', 0),
                'oos_max_drawdown': abs(metrics.get('max_drawdown_pct', 0)),
                'oos_sharpe': metrics.get('sharpe_ratio', 0),
            }

            periods.append(period_result)

            if verbose:
                print(f"  Período {period_num}: OOS {oos_start.date()} - {oos_end.date()}")
                print(f"    Trades: {metrics.get('total_trades', 0)}, WR: {metrics.get('win_rate_pct', 0):.1f}%, PnL: ${total_pnl:.2f}")

        except Exception as e:
            if verbose:
                print(f"  Período {period_num}: Error - {e}")

        # Avanzar al siguiente período
        current_start = oos_start
        period_num += 1

    # Calcular resumen
    if not periods:
        return WalkForwardResult(
            periods=[],
            summary={},
            consistency=0,
            total_trades=0,
            total_pnl=0
        )

    df_periods = pd.DataFrame(periods)

    # Consistencia: % de períodos rentables
    profitable_periods = (df_periods['oos_pnl'] > 0).sum()
    consistency = (profitable_periods / len(df_periods)) * 100

    summary = {
        'n_periods': len(periods),
        'profitable_periods': profitable_periods,
        'consistency': consistency,
        'avg_win_rate': df_periods['oos_win_rate'].mean(),
        'avg_pnl': df_periods['oos_pnl'].mean(),
        'total_pnl': df_periods['oos_pnl'].sum(),
        'avg_profit_factor': df_periods['oos_profit_factor'].mean(),
        'avg_max_drawdown': df_periods['oos_max_drawdown'].mean(),
        'total_trades': df_periods['oos_trades'].sum(),
        'std_pnl': df_periods['oos_pnl'].std(),
        'best_period_pnl': df_periods['oos_pnl'].max(),
        'worst_period_pnl': df_periods['oos_pnl'].min(),
    }

    if verbose:
        print("-" * 50)
        print(f"Resumen Walk-Forward:")
        print(f"  Períodos: {len(periods)}, Rentables: {profitable_periods}")
        print(f"  Consistencia: {consistency:.1f}%")
        print(f"  PnL Total: {summary['total_pnl']:.2f}")
        print(f"  Win Rate Promedio: {summary['avg_win_rate']:.1f}%")

    return WalkForwardResult(
        periods=periods,
        summary=summary,
        consistency=consistency,
        total_trades=int(summary['total_trades']),
        total_pnl=summary['total_pnl']
    )


def _run_backtest(
    df: pd.DataFrame,
    strategy_class: Type,
    params: Dict[str, Any],
    initial_capital: float,
    taker_fee: float,
    symbol: str,
    timeframe: str
) -> Dict[str, float]:
    """
    Ejecuta backtest usando StrategyTrader.

    Returns:
        Dict con métricas del backtest
    """
    from strategytrader.strategy.base import StrategyConfig

    # Preparar datos
    df_backtest = df.copy()
    if isinstance(df_backtest.index, pd.DatetimeIndex):
        df_backtest = df_backtest.reset_index()
        if 'index' in df_backtest.columns:
            df_backtest.rename(columns={'index': 'timestamp'}, inplace=True)

    # Crear configuración con parámetros correctos
    config = StrategyConfig(
        symbol=symbol,
        timeframe=timeframe,
        initial_capital=initial_capital,
        risk_per_trade=0.95,
        max_positions=1,
        taker_fee=taker_fee,
        maker_fee=taker_fee,
        slippage=0.05
    )

    # Instanciar y ejecutar estrategia
    strategy = strategy_class(config, **params)
    strategy.load_data(df_backtest)
    strategy.backtest()

    # Obtener métricas
    metrics = strategy.get_performance_metrics()

    return metrics


def evaluate_walk_forward(
    result: WalkForwardResult,
    min_consistency: float = 60.0,
    min_profit_factor: float = 1.0,
    max_drawdown: float = 30.0
) -> Dict[str, Any]:
    """
    Evalúa resultados de walk-forward con criterios de aceptación.

    Args:
        result: WalkForwardResult
        min_consistency: Consistencia mínima requerida (%)
        min_profit_factor: Profit factor mínimo
        max_drawdown: Drawdown máximo permitido (%)

    Returns:
        Dict con evaluación y recomendaciones
    """
    evaluation = {
        'passed': True,
        'criteria': {},
        'recommendations': []
    }

    # Criterio de consistencia
    if result.consistency >= min_consistency:
        evaluation['criteria']['consistency'] = {
            'passed': True,
            'value': result.consistency,
            'threshold': min_consistency
        }
    else:
        evaluation['passed'] = False
        evaluation['criteria']['consistency'] = {
            'passed': False,
            'value': result.consistency,
            'threshold': min_consistency
        }
        evaluation['recommendations'].append(
            f"Consistencia insuficiente ({result.consistency:.1f}% < {min_consistency}%)"
        )

    # Criterio de profit factor
    avg_pf = result.summary.get('avg_profit_factor', 0)
    if avg_pf >= min_profit_factor:
        evaluation['criteria']['profit_factor'] = {
            'passed': True,
            'value': avg_pf,
            'threshold': min_profit_factor
        }
    else:
        evaluation['passed'] = False
        evaluation['criteria']['profit_factor'] = {
            'passed': False,
            'value': avg_pf,
            'threshold': min_profit_factor
        }
        evaluation['recommendations'].append(
            f"Profit factor bajo ({avg_pf:.2f} < {min_profit_factor})"
        )

    # Criterio de drawdown
    avg_dd = result.summary.get('avg_max_drawdown', 0)
    if avg_dd <= max_drawdown:
        evaluation['criteria']['max_drawdown'] = {
            'passed': True,
            'value': avg_dd,
            'threshold': max_drawdown
        }
    else:
        evaluation['passed'] = False
        evaluation['criteria']['max_drawdown'] = {
            'passed': False,
            'value': avg_dd,
            'threshold': max_drawdown
        }
        evaluation['recommendations'].append(
            f"Drawdown excesivo ({avg_dd:.1f}% > {max_drawdown}%)"
        )

    # Estabilidad de PnL
    if result.summary.get('std_pnl', 0) > abs(result.summary.get('avg_pnl', 1)) * 2:
        evaluation['recommendations'].append(
            "Alta variabilidad en PnL entre períodos - considerar filtros adicionales"
        )

    # Calificación general
    passed_criteria = sum(1 for c in evaluation['criteria'].values() if c['passed'])
    total_criteria = len(evaluation['criteria'])
    evaluation['score'] = (passed_criteria / total_criteria) * 100 if total_criteria > 0 else 0

    return evaluation


def plot_walk_forward_results(
    result: WalkForwardResult,
    figsize: tuple = (14, 10)
) -> None:
    """
    Visualiza resultados de walk-forward.

    Args:
        result: WalkForwardResult
        figsize: Tamaño de la figura
    """
    import matplotlib.pyplot as plt

    df = result.to_dataframe()

    if df.empty:
        print("No hay datos para visualizar")
        return

    fig, axes = plt.subplots(2, 2, figsize=figsize)

    # PnL por período
    colors = ['green' if pnl > 0 else 'red' for pnl in df['oos_pnl']]
    axes[0, 0].bar(df['period'], df['oos_pnl'], color=colors, alpha=0.7)
    axes[0, 0].axhline(y=0, color='gray', linestyle='--')
    axes[0, 0].set_xlabel('Período')
    axes[0, 0].set_ylabel('PnL')
    axes[0, 0].set_title('PnL por Período OOS')

    # PnL acumulado
    df['cumulative_pnl'] = df['oos_pnl'].cumsum()
    axes[0, 1].plot(df['period'], df['cumulative_pnl'], marker='o', color='blue')
    axes[0, 1].fill_between(df['period'], 0, df['cumulative_pnl'], alpha=0.3)
    axes[0, 1].axhline(y=0, color='gray', linestyle='--')
    axes[0, 1].set_xlabel('Período')
    axes[0, 1].set_ylabel('PnL Acumulado')
    axes[0, 1].set_title('PnL Acumulado')

    # Win Rate por período
    axes[1, 0].bar(df['period'], df['oos_win_rate'], color='steelblue', alpha=0.7)
    axes[1, 0].axhline(y=50, color='gray', linestyle='--')
    axes[1, 0].set_xlabel('Período')
    axes[1, 0].set_ylabel('Win Rate (%)')
    axes[1, 0].set_title('Win Rate por Período OOS')
    axes[1, 0].set_ylim(0, 100)

    # Drawdown por período
    axes[1, 1].bar(df['period'], df['oos_max_drawdown'], color='coral', alpha=0.7)
    axes[1, 1].set_xlabel('Período')
    axes[1, 1].set_ylabel('Max Drawdown (%)')
    axes[1, 1].set_title('Max Drawdown por Período OOS')

    plt.tight_layout()
    plt.show()

    # Imprimir resumen
    print(f"\nResumen Walk-Forward:")
    print(f"  Consistencia: {result.consistency:.1f}%")
    print(f"  Total PnL: {result.total_pnl:.2f}")
    print(f"  Total Trades: {result.total_trades}")
