"""
API Routes Module

Contains route handlers organized by domain:
- exchanges: Exchange listing and info endpoints
- ohlcv: OHLCV data retrieval endpoints
- ml: Machine learning indicator endpoints
- strategies: Strategy management and trade endpoints
"""

from .exchanges import router as exchanges_router
from .ohlcv import router as ohlcv_router
from .ml import router as ml_router
from .strategies import router as strategies_router

__all__ = [
    'exchanges_router',
    'ohlcv_router',
    'ml_router',
    'strategies_router',
]
