"""
Strategy Routes

Endpoints for strategy management, trades, and performance.
"""

import logging
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Query

from ..models import (
    Trade,
    TradesResponse,
    PerformanceMetrics,
    StrategyInfo,
    StrategiesResponse,
)
from ..services import get_strategy, get_all_strategies

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["strategies"])


@router.get("/strategies", response_model=StrategiesResponse)
async def list_strategies():
    """List all registered strategies."""
    strategies = []

    for strategy_id, strategy in get_all_strategies().items():
        strategies.append(StrategyInfo(
            id=strategy_id,
            name=strategy.__class__.__name__,
            symbol=strategy.config.symbol,
            timeframe=strategy.config.timeframe,
            total_trades=len(strategy.closed_trades),
            is_active=len(strategy.positions) > 0
        ))

    return StrategiesResponse(strategies=strategies)


@router.get("/trades/{strategy_id}", response_model=TradesResponse)
async def get_trades(
    strategy_id: str,
    start_time: Optional[str] = Query(None, description="Filter from (ISO format)"),
    end_time: Optional[str] = Query(None, description="Filter to (ISO format)"),
    position_type: Optional[str] = Query(None, description="Filter by type: LONG or SHORT"),
    profitable_only: Optional[bool] = Query(None, description="Only profitable trades")
):
    """
    Get trades for a strategy.

    Supports optional filters by:
    - Time range (start_time, end_time)
    - Position type (LONG/SHORT)
    - Profitable only
    """
    strategy = get_strategy(strategy_id)
    if not strategy:
        all_strategies = list(get_all_strategies().keys())
        raise HTTPException(
            status_code=404,
            detail=f"Estrategia '{strategy_id}' no encontrada. Estrategias disponibles: {all_strategies}"
        )

    trades = strategy.closed_trades.copy()

    # Apply filters
    if start_time:
        try:
            start_dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
            trades = [t for t in trades if t['entry_time'] >= start_dt]
        except ValueError:
            raise HTTPException(status_code=400, detail="start_time debe estar en formato ISO")

    if end_time:
        try:
            end_dt = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
            trades = [t for t in trades if t['exit_time'] <= end_dt]
        except ValueError:
            raise HTTPException(status_code=400, detail="end_time debe estar en formato ISO")

    if position_type:
        position_type_upper = position_type.upper()
        if position_type_upper not in ['LONG', 'SHORT']:
            raise HTTPException(status_code=400, detail="position_type debe ser LONG o SHORT")
        trades = [t for t in trades if t.get('position_type') == position_type_upper]

    if profitable_only:
        trades = [t for t in trades if t['pnl'] > 0]

    # Convert to response format
    trades_response = []
    for i, t in enumerate(trades):
        entry_time = t['entry_time']
        exit_time = t['exit_time']

        if hasattr(entry_time, 'isoformat'):
            entry_time = entry_time.isoformat()
        else:
            entry_time = str(entry_time)

        if hasattr(exit_time, 'isoformat'):
            exit_time = exit_time.isoformat()
        else:
            exit_time = str(exit_time)

        trades_response.append(Trade(
            id=f"{strategy_id}-trade-{i}",
            entry_time=entry_time,
            exit_time=exit_time,
            entry_price=t['entry_price'],
            exit_price=t['exit_price'],
            quantity=t['quantity'],
            position_type=t.get('position_type', 'LONG'),
            pnl=t['pnl'],
            return_pct=t['return_pct'],
            reason=t['reason']
        ))

    return TradesResponse(
        trades=trades_response,
        symbol=strategy.config.symbol,
        strategy_name=strategy.__class__.__name__,
        total_trades=len(trades_response)
    )


@router.get("/performance/{strategy_id}", response_model=PerformanceMetrics)
async def get_performance(strategy_id: str):
    """Get performance metrics for a strategy."""
    strategy = get_strategy(strategy_id)
    if not strategy:
        raise HTTPException(
            status_code=404,
            detail=f"Estrategia '{strategy_id}' no encontrada"
        )

    metrics = strategy.get_performance_metrics()

    if not metrics:
        raise HTTPException(
            status_code=404,
            detail="No hay datos de performance disponibles. Ejecute backtest() primero."
        )

    return PerformanceMetrics(
        total_trades=metrics.get('total_trades', 0),
        winning_trades=metrics.get('winning_trades', 0),
        losing_trades=metrics.get('losing_trades', 0),
        win_rate=metrics.get('win_rate_pct', 0),
        profit_factor=metrics.get('profit_factor', 0),
        total_return_pct=metrics.get('total_return_pct', 0),
        max_drawdown_pct=metrics.get('max_drawdown_pct', 0),
        final_capital=metrics.get('final_capital', 0),
        avg_win=metrics.get('avg_win', 0),
        avg_loss=metrics.get('avg_loss', 0),
        sharpe_ratio=metrics.get('sharpe_ratio', 0)
    )


@router.get("/equity/{strategy_id}")
async def get_equity_curve(strategy_id: str):
    """Get the equity curve for a strategy."""
    strategy = get_strategy(strategy_id)
    if not strategy:
        raise HTTPException(
            status_code=404,
            detail=f"Estrategia '{strategy_id}' no encontrada"
        )

    return {
        "strategy_id": strategy_id,
        "initial_capital": strategy.config.initial_capital,
        "equity_curve": strategy.equity_curve,
        "final_capital": strategy.equity_curve[-1] if strategy.equity_curve else strategy.config.initial_capital
    }
