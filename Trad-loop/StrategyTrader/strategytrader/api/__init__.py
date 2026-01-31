"""
API Module

Provides REST API functionality for the trading framework.

Components:
- app: FastAPI application with all routes
- routes/: Organized route handlers by domain
- models: Pydantic models for request/response validation
- services: Shared services (strategy registry, CCXT cache)

Example usage:
--------------
# Start the API server
uvicorn strategytrader.api:app --reload

# Or import specific components
from strategytrader.api import register_strategy
from strategytrader.api.models import Trade, TradesResponse
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .services import (
    register_strategy,
    unregister_strategy,
    clear_all_strategies,
    get_strategy,
    get_all_strategies,
)
from .routes import (
    exchanges_router,
    ohlcv_router,
    ml_router,
    strategies_router,
)

# Create FastAPI app
app = FastAPI(
    title="Trad-O StrategyTrader API",
    description="API REST para backtesting, optimización y paper trading",
    version="1.0.0"
)

# Expose strategy registry for backward compatibility with tests
from .services import _strategy_registry

# Expose DATA_EXTRACTOR_AVAILABLE for backward compatibility
# (used by tests for patching)
from .services import DATA_EXTRACTOR_AVAILABLE

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(exchanges_router)
app.include_router(ohlcv_router)
app.include_router(ml_router)
app.include_router(strategies_router)

# Register paper trading routes
from strategytrader.paper_trading_api import register_paper_trading_routes
register_paper_trading_routes(app)

# Register backtest and optimization routes
from strategytrader.backtest_api import register_backtest_routes
register_backtest_routes(app)


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "status": "running",
        "service": "Trad-loop API",
        "version": "1.0.0",
        "features": ["backtest", "optimization", "paper-trading", "ohlcv"]
    }


__all__ = [
    'app',
    'register_strategy',
    'unregister_strategy',
    'clear_all_strategies',
    'get_strategy',
    'get_all_strategies',
]
