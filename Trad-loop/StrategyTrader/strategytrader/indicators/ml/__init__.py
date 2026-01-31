"""
ML Indicators module - Machine Learning based technical indicators.

This module provides ML-based probability indicators for detecting
local minima and maxima using Random Forest models.

Available indicators:
- min_max_probability: Calculates probability of local min/max using trained RF models
- calculate_ml_features: Calculates the 130+ features needed by the ML models

Example usage:
    >>> from strategytrader.indicators.ml import min_max_probability
    >>> result = min_max_probability(df)
    >>> print(result.prob_minimo)  # Probability of local minimum (0-1)
    >>> print(result.prob_maximo)  # Probability of local maximum (0-1)
"""

from .probability import min_max_probability, MinMaxProbabilityResult
from .features import calculate_ml_features

__all__ = [
    "min_max_probability",
    "MinMaxProbabilityResult",
    "calculate_ml_features",
]
