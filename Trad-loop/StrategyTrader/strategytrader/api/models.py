"""
API Pydantic Models

Data models for API request/response validation.
"""

from pydantic import BaseModel
from typing import List, Dict, Any, Optional


# ============ Trade Models ============

class Trade(BaseModel):
    """Individual trade representation."""
    id: str
    entry_time: str  # ISO format
    exit_time: str   # ISO format
    entry_price: float
    exit_price: float
    quantity: float
    position_type: str  # 'LONG' | 'SHORT'
    pnl: float
    return_pct: float
    reason: str


class TradesResponse(BaseModel):
    """Response containing trades list."""
    trades: List[Trade]
    symbol: str
    strategy_name: str
    total_trades: int


# ============ Performance Models ============

class PerformanceMetrics(BaseModel):
    """Performance metrics for a strategy."""
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    profit_factor: float
    total_return_pct: float
    max_drawdown_pct: float
    final_capital: float
    avg_win: float
    avg_loss: float
    sharpe_ratio: float


# ============ Strategy Models ============

class StrategyInfo(BaseModel):
    """Strategy information summary."""
    id: str
    name: str
    symbol: str
    timeframe: str
    total_trades: int
    is_active: bool


class StrategiesResponse(BaseModel):
    """Response containing strategies list."""
    strategies: List[StrategyInfo]


# ============ OHLCV Models ============

class OHLCVResponse(BaseModel):
    """Response from OHLCV endpoint."""
    symbol: str
    timeframe: str
    exchange: str
    count: int
    warmup_count: int = 0
    data: List[Dict[str, Any]]


# ============ ML Models ============

class OHLCVCandle(BaseModel):
    """Single OHLCV candle for ML probability calculation."""
    timestamp: str
    open: float
    high: float
    low: float
    close: float
    volume: float


class MLProbabilityRequest(BaseModel):
    """Request for ML probability calculation."""
    data: List[OHLCVCandle]


class MLProbabilityResponse(BaseModel):
    """Response with ML probability values."""
    prob_minimo: List[float]
    prob_maximo: List[float]
