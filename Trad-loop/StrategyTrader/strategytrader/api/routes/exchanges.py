"""
Exchange Routes

Endpoints for exchange information and symbol listing.
"""

import logging
from typing import Dict, List
from fastapi import APIRouter, HTTPException

from ..services import (
    get_ccxt_adapter,
    is_data_extractor_available,
    get_data_service,
    get_list_available_exchanges,
    get_exchanges_by_category_func,
    DATA_EXTRACTOR_AVAILABLE,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["exchanges"])


@router.get("/exchanges")
async def get_exchanges():
    """
    List all available exchanges.

    Returns:
        - exchanges: Complete list of 100+ CCXT-supported exchanges
        - by_category: Exchanges grouped by category (tier_1, tier_2, futures, dex)
        - configured: Exchanges with specific configuration (Binance, Kraken)
    """
    if not is_data_extractor_available():
        raise HTTPException(status_code=503, detail="DataExtractor no disponible")

    list_exchanges = get_list_available_exchanges()
    by_category = get_exchanges_by_category_func()
    data_service = get_data_service()

    return {
        "exchanges": list_exchanges(),
        "by_category": by_category(),
        "configured": data_service.get_available_exchanges()
    }


@router.get("/exchanges/{exchange_id}/symbols")
async def get_symbols(exchange_id: str):
    """
    List available symbols on an exchange.

    Args:
        exchange_id: Exchange ID (e.g., binance, kraken, bybit)

    Returns:
        List of available trading pairs (e.g., BTC/USDT, ETH/USD)
    """
    if not is_data_extractor_available():
        raise HTTPException(status_code=503, detail="DataExtractor no disponible")

    try:
        adapter = get_ccxt_adapter(exchange_id)
        symbols = adapter.get_supported_symbols()
        return {
            "exchange": exchange_id,
            "count": len(symbols),
            "symbols": symbols
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al obtener simbolos: {str(e)}")


@router.get("/exchanges/{exchange_id}/symbols/catalog")
async def get_symbols_catalog(exchange_id: str):
    """
    Get an organized symbol catalog from the exchange.

    Groups symbols by quote currency (USDT, BTC, ETH, etc.)
    and includes a list of popular symbols at the beginning.

    Returns:
        - exchange: Exchange ID
        - total: Total symbol count
        - popular: List of popular symbols (BTC, ETH, etc. against USDT)
        - by_quote: Symbols grouped by quote currency
    """
    if not is_data_extractor_available():
        raise HTTPException(status_code=503, detail="DataExtractor no disponible")

    try:
        adapter = get_ccxt_adapter(exchange_id)
        symbols = adapter.get_supported_symbols()

        # Popular symbols (common pairs against USDT)
        popular_bases = ['BTC', 'ETH', 'BNB', 'SOL', 'XRP', 'DOGE', 'ADA', 'AVAX', 'DOT', 'LINK',
                         'MATIC', 'UNI', 'ATOM', 'LTC', 'ETC', 'XLM', 'ALGO', 'NEAR', 'FTM', 'SAND']
        popular_quotes = ['USDT', 'USDC', 'USD', 'BUSD']

        popular = []
        for base in popular_bases:
            for quote in popular_quotes:
                pair = f"{base}/{quote}"
                if pair in symbols:
                    popular.append(pair)
                    break

        # Group by quote currency
        by_quote: Dict[str, List[str]] = {}
        for symbol in symbols:
            if '/' in symbol:
                parts = symbol.split('/')
                quote = parts[1].split(':')[0]
                if quote not in by_quote:
                    by_quote[quote] = []
                by_quote[quote].append(symbol)

        # Sort by symbol count (most popular first)
        sorted_quotes = sorted(by_quote.keys(), key=lambda q: len(by_quote[q]), reverse=True)
        by_quote_sorted = {q: sorted(by_quote[q]) for q in sorted_quotes}

        return {
            "exchange": exchange_id,
            "total": len(symbols),
            "popular": popular,
            "by_quote": by_quote_sorted,
            "quote_currencies": sorted_quotes
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al obtener catalogo: {str(e)}")


@router.get("/exchanges/{exchange_id}/info")
async def get_exchange_info(exchange_id: str):
    """
    Get detailed exchange information.

    Returns:
        - exchange_id: Exchange ID
        - name: Exchange name
        - has_ohlcv: Whether it supports OHLCV data
        - supported_timeframes: List of available timeframes
        - rate_limit: Request limit (ms between requests)
    """
    if not is_data_extractor_available():
        raise HTTPException(status_code=503, detail="DataExtractor no disponible")

    try:
        adapter = get_ccxt_adapter(exchange_id)
        return adapter.get_exchange_info()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al obtener info: {str(e)}")
