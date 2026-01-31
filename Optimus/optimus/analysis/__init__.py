"""
Módulo de análisis estadístico de trades.
"""

from .trade_mapper import map_trades_to_features, get_entry_features
from .correlation import calculate_correlations, calculate_point_biserial
from .feature_importance import calculate_importance, plot_importance
from .quartile_analysis import analyze_by_quartiles, plot_quartile_analysis

__all__ = [
    'map_trades_to_features',
    'get_entry_features',
    'calculate_correlations',
    'calculate_point_biserial',
    'calculate_importance',
    'plot_importance',
    'analyze_by_quartiles',
    'plot_quartile_analysis',
]
