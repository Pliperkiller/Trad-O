"""
Módulo de análisis multi-activo y diversificación.
"""

from .diversification import (
    analyze_correlation_oos,
    calculate_portfolio_metrics,
    plot_correlation_matrix
)

__all__ = [
    'analyze_correlation_oos',
    'calculate_portfolio_metrics',
    'plot_correlation_matrix',
]
