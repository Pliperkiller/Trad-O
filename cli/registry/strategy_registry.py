"""
Strategy registry for the CLI.

Loads strategy metadata from backtest_api without starting FastAPI.
"""

from typing import Dict, Any, Optional

_loaded = False


def _ensure_loaded():
    global _loaded
    if _loaded:
        return
    from strategytrader.backtest_api import _register_all_strategies
    _register_all_strategies()
    _loaded = True


def get_strategies() -> Dict[str, Dict[str, Any]]:
    _ensure_loaded()
    from strategytrader.backtest_api import _available_strategies
    return _available_strategies


def get_strategy(strategy_id: str) -> Optional[Dict[str, Any]]:
    strategies = get_strategies()
    return strategies.get(strategy_id)
