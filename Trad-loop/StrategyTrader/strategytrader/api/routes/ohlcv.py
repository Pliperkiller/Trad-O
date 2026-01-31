"""
OHLCV Routes

Endpoints for OHLCV (candlestick) data retrieval.
"""

import logging
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Query
import pandas as pd

from ..models import OHLCVResponse
from ..services import get_ccxt_adapter, is_data_extractor_available

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["ohlcv"])

# Timeframe mappings
TIMEFRAME_MAP = {
    "1m": "ONE_MINUTE",
    "5m": "FIVE_MINUTES",
    "15m": "FIFTEEN_MINUTES",
    "30m": "THIRTY_MINUTES",
    "1h": "ONE_HOUR",
    "2h": "TWO_HOURS",
    "4h": "FOUR_HOURS",
    "6h": "SIX_HOURS",
    "12h": "TWELVE_HOURS",
    "1d": "ONE_DAY",
    "3d": "THREE_DAYS",
    "1w": "ONE_WEEK",
    "1M": "ONE_MONTH",
}

TIMEFRAME_MINUTES = {
    "1m": 1,
    "5m": 5,
    "15m": 15,
    "30m": 30,
    "1h": 60,
    "2h": 120,
    "4h": 240,
    "6h": 360,
    "12h": 720,
    "1d": 1440,
    "3d": 4320,
    "1w": 10080,
    "1M": 43200,
}


@router.get("/ohlcv", response_model=OHLCVResponse)
async def get_ohlcv(
    exchange: str = Query(..., description="Exchange ID (e.g., binance)"),
    symbol: str = Query(..., description="Trading pair (e.g., BTC/USDT)"),
    timeframe: str = Query(..., description="Timeframe (e.g., 1m, 5m, 1h, 1d)"),
    start: str = Query(..., description="Start date (ISO format: 2024-01-01T00:00:00)"),
    end: str = Query(..., description="End date (ISO format: 2024-01-31T23:59:59)"),
    warmup_candles: int = Query(200, description="Additional candles for indicator warmup (default: 200 for frontend display)"),
    clear_cache: bool = Query(False, description="Clear cache of other symbols before fetching (default: False to preserve cache for backtest/optimization)"),
):
    """
    Get OHLCV (candlestick) data from an exchange.

    Data is fetched directly from the exchange via CCXT.
    For large date ranges, consider using the async extraction endpoint.

    The warmup_candles parameter allows fetching additional candles before the requested
    range so technical indicators (EMA, RSI, MACD, etc.) have enough historical data
    to calculate accurate values from the start of the range.

    The clear_cache parameter (default False) clears cached data of OTHER symbols before fetching.
    Set to True when changing symbols to free disk space.
    The current symbol's data is always preserved for backtest/optimization to reuse.

    Returns:
        - symbol: Trading pair
        - timeframe: Timeframe
        - exchange: Source exchange
        - count: Number of candles
        - warmup_count: Number of warmup candles at the start
        - data: List of candles [{timestamp, open, high, low, close, volume}]
    """
    if not is_data_extractor_available():
        raise HTTPException(status_code=503, detail="DataExtractor no disponible")

    # Clear cache of OTHER symbols if requested (default for frontend)
    # This keeps the current symbol's data so backtest/optimization can reuse it
    if clear_cache:
        try:
            from strategytrader.backtest_api import get_ohlcv_cache
            ohlcv_cache = get_ohlcv_cache()
            deleted = ohlcv_cache.clear(keep_symbol=symbol)
            if deleted > 0:
                logger.info(f"[OHLCV] Cleared {deleted} files (kept: {symbol})")
        except ImportError:
            pass

    try:
        adapter = get_ccxt_adapter(exchange)

        if timeframe not in TIMEFRAME_MAP:
            raise HTTPException(
                status_code=400,
                detail=f"Timeframe '{timeframe}' no valido. Opciones: {list(TIMEFRAME_MAP.keys())}"
            )

        # Get the Timeframe enum
        from dataextractor.domain import Timeframe as TF
        tf_enum = getattr(TF, TIMEFRAME_MAP[timeframe])

        # Parse dates
        try:
            start_dt = datetime.fromisoformat(start.replace('Z', '+00:00'))
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de fecha inicio invalido. Use ISO format.")

        try:
            end_dt = datetime.fromisoformat(end.replace('Z', '+00:00'))
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de fecha fin invalido. Use ISO format.")

        if start_dt >= end_dt:
            raise HTTPException(status_code=400, detail="La fecha inicio debe ser anterior a la fecha fin")

        # Calculate extended start for indicator warmup
        if warmup_candles > 0:
            warmup_minutes = warmup_candles * TIMEFRAME_MINUTES[timeframe]
            extended_start_dt = start_dt - timedelta(minutes=warmup_minutes)
        else:
            extended_start_dt = start_dt

        # Try to get data from shared cache
        try:
            from strategytrader.backtest_api import get_ohlcv_cache
            ohlcv_cache = get_ohlcv_cache()
            extended_start_iso = extended_start_dt.isoformat()
            end_iso = end_dt.isoformat()

            df = ohlcv_cache.get(exchange, symbol, timeframe, extended_start_iso, end_iso)

            if df is None:
                # Cache miss - download from exchange
                df = adapter.fetch_ohlcv(symbol, tf_enum, extended_start_dt, end_dt)

                # Store in cache for future backtest/optimization
                if len(df) > 0:
                    ohlcv_cache.set(exchange, symbol, timeframe, extended_start_iso, end_iso, df)
                    logger.info(f"[OHLCV] Cached {len(df)} candles for {exchange}:{symbol}:{timeframe}")
            else:
                logger.info(f"[OHLCV] Cache hit for {exchange}:{symbol}:{timeframe} ({len(df)} candles)")
        except ImportError:
            # If backtest_api not available, fetch directly
            df = adapter.fetch_ohlcv(symbol, tf_enum, extended_start_dt, end_dt)

        # Calculate warmup count
        actual_warmup_count = 0
        if warmup_candles > 0 and 'timestamp' in df.columns and len(df) > 0:
            try:
                start_naive = start_dt.replace(tzinfo=None) if start_dt.tzinfo else start_dt
                timestamps = df['timestamp']

                if len(timestamps) > 0:
                    first_ts = timestamps.iloc[0]
                    if isinstance(first_ts, (int, float)):
                        if first_ts > 1e12:
                            timestamps = pd.to_datetime(timestamps, unit='ms')
                        else:
                            timestamps = pd.to_datetime(timestamps, unit='s')
                    elif hasattr(first_ts, 'tzinfo') and first_ts.tzinfo:
                        timestamps = timestamps.dt.tz_localize(None)

                warmup_mask = timestamps < start_naive
                actual_warmup_count = int(warmup_mask.sum())
            except Exception as e:
                logger.warning(f"Could not calculate warmup count: {e}")
                actual_warmup_count = 0

        # Convert timestamp to ISO string for JSON
        data = df.to_dict(orient='records')
        for row in data:
            if 'timestamp' in row and hasattr(row['timestamp'], 'isoformat'):
                row['timestamp'] = row['timestamp'].isoformat()

        return OHLCVResponse(
            symbol=symbol,
            timeframe=timeframe,
            exchange=exchange,
            count=len(data),
            warmup_count=actual_warmup_count,
            data=data
        )

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al obtener datos OHLCV: {str(e)}")
