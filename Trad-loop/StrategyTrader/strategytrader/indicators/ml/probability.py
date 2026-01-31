"""
ML Probability Indicator for detecting local minima and maxima.

Uses trained Random Forest models to predict the probability that
the current bar represents a local minimum or maximum.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import logging

import numpy as np
import pandas as pd

from strategytrader.indicators.base import IndicatorResult
from .features import calculate_ml_features, FINAL_FEATURES_MIN, FINAL_FEATURES_MAX

logger = logging.getLogger(__name__)

# Default models directory
MODELS_DIR = Path(__file__).parent / "models"


@dataclass
class MinMaxProbabilityResult(IndicatorResult):
    """Result from Min/Max probability calculation."""
    prob_minimo: pd.Series  # Probability 0-1 that current bar is a local minimum
    prob_maximo: pd.Series  # Probability 0-1 that current bar is a local maximum


def _load_models(model_dir: Optional[Path] = None):
    """
    Load the trained Random Forest models.

    Args:
        model_dir: Directory containing the model files. Defaults to models/ subdirectory.

    Returns:
        Tuple of (model_min, model_max) or (None, None) if models not found.
    """
    if model_dir is None:
        model_dir = MODELS_DIR

    model_min_path = model_dir / "model_min_normalized.joblib"
    model_max_path = model_dir / "model_max_normalized.joblib"

    if not model_min_path.exists() or not model_max_path.exists():
        logger.warning(
            f"ML models not found in {model_dir}. "
            "Please copy model_min_normalized.joblib and model_max_normalized.joblib "
            "to the models directory."
        )
        return None, None

    try:
        import joblib
        model_min = joblib.load(model_min_path)
        model_max = joblib.load(model_max_path)
        logger.info(f"Loaded ML models from {model_dir}")
        return model_min, model_max
    except Exception as e:
        logger.error(f"Error loading ML models: {e}")
        return None, None


# Cached models (loaded on first use)
_cached_models = None


def _get_models(model_path: Optional[Path] = None):
    """Get cached models or load them if needed."""
    global _cached_models

    if model_path is not None:
        # Custom path requested, load fresh
        return _load_models(model_path)

    if _cached_models is None:
        _cached_models = _load_models()

    return _cached_models


def min_max_probability(
    df: pd.DataFrame,
    model_path: Optional[Path] = None,
    return_features: bool = False
) -> MinMaxProbabilityResult:
    """
    Calculate probability of local minimum and maximum using ML models.

    This indicator uses trained Random Forest models to predict whether
    the current price bar represents a local minimum or maximum. The models
    were trained on normalized features that are scale-invariant.

    Args:
        df: DataFrame with OHLCV columns (open, high, low, close, volume).
            Optionally includes 'timestamp' for time-based features.
        model_path: Optional custom path to models directory.
            If None, uses default models/ subdirectory.
        return_features: If True, also returns the calculated features DataFrame.

    Returns:
        MinMaxProbabilityResult with:
            - prob_minimo: Series of probabilities (0-1) for local minimum
            - prob_maximo: Series of probabilities (0-1) for local maximum

    Example:
        >>> from strategytrader.indicators.ml import min_max_probability
        >>> result = min_max_probability(df)
        >>> # Buy signal when prob_minimo > 0.80
        >>> buy_signal = result.prob_minimo > 0.80
        >>> # Sell signal when prob_maximo > 0.75
        >>> sell_signal = result.prob_maximo > 0.75

    Notes:
        - High prob_minimo suggests the current bar is near a local bottom
        - High prob_maximo suggests the current bar is near a local top
        - The models were trained on BTC/USDT 15m data but should work
          on other assets/timeframes due to normalized features
        - If models are not loaded, returns NaN probabilities
    """
    # Calculate all features
    df_features = calculate_ml_features(df)

    # Get models
    model_min, model_max = _get_models(model_path)

    # Initialize probability series with NaN
    prob_minimo = pd.Series(index=df_features.index, dtype=float)
    prob_maximo = pd.Series(index=df_features.index, dtype=float)
    prob_minimo[:] = np.nan
    prob_maximo[:] = np.nan

    if model_min is None or model_max is None:
        logger.warning("ML models not available, returning NaN probabilities")
        return MinMaxProbabilityResult(
            prob_minimo=prob_minimo,
            prob_maximo=prob_maximo
        )

    try:
        # Prepare features for MIN model
        X_min = df_features[FINAL_FEATURES_MIN].copy()
        X_min = X_min.replace([np.inf, -np.inf], np.nan).fillna(0)

        # Prepare features for MAX model
        X_max = df_features[FINAL_FEATURES_MAX].copy()
        X_max = X_max.replace([np.inf, -np.inf], np.nan).fillna(0)

        # Get predictions (probability of class 1)
        prob_minimo_values = model_min.predict_proba(X_min)[:, 1]
        prob_maximo_values = model_max.predict_proba(X_max)[:, 1]

        # Create series with proper index
        prob_minimo = pd.Series(prob_minimo_values, index=df_features.index)
        prob_maximo = pd.Series(prob_maximo_values, index=df_features.index)

    except Exception as e:
        logger.error(f"Error calculating ML probabilities: {e}")

    return MinMaxProbabilityResult(
        prob_minimo=prob_minimo,
        prob_maximo=prob_maximo
    )


def clear_model_cache():
    """Clear the cached models, forcing a reload on next use."""
    global _cached_models
    _cached_models = None
