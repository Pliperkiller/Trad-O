"""
ML Indicator Routes

Endpoints for machine learning-based indicators.
"""

import logging
import pandas as pd
from fastapi import APIRouter, HTTPException

from ..models import MLProbabilityRequest, MLProbabilityResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/indicators", tags=["ml"])


@router.post("/ml-probability", response_model=MLProbabilityResponse)
async def calculate_ml_probability(request: MLProbabilityRequest):
    """
    Calculate ML-based probability of local minimum and maximum for each candle.

    Uses trained Random Forest models to predict the probability that each bar
    represents a local minimum or maximum. The models were trained on 130+
    normalized features that are price-scale invariant.

    Input:
        data: List of OHLCV candles with timestamp, open, high, low, close, volume

    Returns:
        prob_minimo: List of probabilities (0-1) for local minimum at each bar
        prob_maximo: List of probabilities (0-1) for local maximum at each bar

    Note:
        - High prob_minimo suggests the current bar is near a local bottom (buy signal)
        - High prob_maximo suggests the current bar is near a local top (sell signal)
        - Requires at least 60 candles for accurate predictions (due to feature calculation)
    """
    try:
        from strategytrader.indicators.ml import min_max_probability

        # Convert request data to DataFrame
        df = pd.DataFrame([{
            'timestamp': pd.to_datetime(c.timestamp),
            'open': c.open,
            'high': c.high,
            'low': c.low,
            'close': c.close,
            'volume': c.volume
        } for c in request.data])

        # Calculate probabilities
        result = min_max_probability(df)

        # Convert to lists, replacing NaN with 0
        prob_minimo = result.prob_minimo.fillna(0).tolist()
        prob_maximo = result.prob_maximo.fillna(0).tolist()

        return MLProbabilityResponse(
            prob_minimo=prob_minimo,
            prob_maximo=prob_maximo
        )

    except ImportError as e:
        raise HTTPException(
            status_code=503,
            detail=f"ML indicators module not available: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error calculating ML probabilities: {str(e)}"
        )
