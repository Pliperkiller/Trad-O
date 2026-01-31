"""
API Services

Shared services for API functionality:
- Strategy registry for storing strategy instances
- CCXT adapter cache for exchange connections
- DataExtractor availability check
"""

import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# ============ DataExtractor Availability ============

# Check if DataExtractor is available
try:
    from dataextractor.application.services import DataExtractionService
    from dataextractor.infrastructure.exchanges.ccxt_adapter import (
        list_available_exchanges,
        get_exchanges_by_category
    )
    DATA_EXTRACTOR_AVAILABLE = True
    _data_service = DataExtractionService()
except ImportError as e:
    logger.warning(f"DataExtractor not available: {e}")
    DATA_EXTRACTOR_AVAILABLE = False
    _data_service = None
    list_available_exchanges = None
    get_exchanges_by_category = None


def is_data_extractor_available() -> bool:
    """
    Check if DataExtractor is available.

    This function is used by endpoints to check availability at runtime,
    allowing tests to patch DATA_EXTRACTOR_AVAILABLE.
    """
    # Import from parent module to allow patching
    from strategytrader import api
    return getattr(api, 'DATA_EXTRACTOR_AVAILABLE', DATA_EXTRACTOR_AVAILABLE)


def get_data_service():
    """Get the DataExtractionService instance."""
    return _data_service


def get_list_available_exchanges():
    """Get the list_available_exchanges function."""
    return list_available_exchanges


def get_exchanges_by_category_func():
    """Get the get_exchanges_by_category function."""
    return get_exchanges_by_category

# ============ Strategy Registry ============

_strategy_registry: Dict[str, Any] = {}


def register_strategy(strategy_id: str, strategy_instance: Any) -> str:
    """
    Register a strategy to expose its trades via API.

    Usage:
        from strategytrader.api import register_strategy
        from strategytrader.strategy import MovingAverageCrossoverStrategy

        strategy = MovingAverageCrossoverStrategy(config)
        strategy.load_data(data)
        strategy.backtest()

        register_strategy("my-strategy", strategy)

    Args:
        strategy_id: Unique identifier for the strategy
        strategy_instance: The strategy instance to register

    Returns:
        The registered strategy ID
    """
    _strategy_registry[strategy_id] = strategy_instance
    return strategy_id


def unregister_strategy(strategy_id: str) -> bool:
    """
    Unregister a strategy.

    Args:
        strategy_id: ID of the strategy to unregister

    Returns:
        True if strategy was found and removed, False otherwise
    """
    if strategy_id in _strategy_registry:
        del _strategy_registry[strategy_id]
        return True
    return False


def clear_all_strategies():
    """Clear all registered strategies."""
    _strategy_registry.clear()


def get_strategy(strategy_id: str) -> Optional[Any]:
    """
    Get a registered strategy by ID.

    Args:
        strategy_id: ID of the strategy

    Returns:
        Strategy instance or None if not found
    """
    return _strategy_registry.get(strategy_id)


def get_all_strategies() -> Dict[str, Any]:
    """
    Get all registered strategies.

    Returns:
        Dictionary mapping strategy IDs to instances
    """
    return _strategy_registry.copy()


# ============ CCXT Adapter Cache ============

_ccxt_instances: Dict[str, Any] = {}


def get_ccxt_adapter(exchange_id: str):
    """
    Get cached CCXT adapter or create new one.

    Args:
        exchange_id: Exchange identifier (e.g., 'binance', 'kraken')

    Returns:
        CCXTAdapter instance

    Raises:
        RuntimeError: If DataExtractor is not available
    """
    try:
        from dataextractor.infrastructure.exchanges.ccxt_adapter import CCXTAdapter
    except ImportError as e:
        raise RuntimeError(f"DataExtractor not available: {e}")

    if exchange_id not in _ccxt_instances:
        _ccxt_instances[exchange_id] = CCXTAdapter(exchange_id)
    return _ccxt_instances[exchange_id]


def clear_ccxt_cache():
    """Clear all cached CCXT adapters."""
    _ccxt_instances.clear()
