"""
Módulo de diseño y simulación de filtros.
"""

from .simulator import simulate_filter, FilterResult
from .combinator import generate_filter_combinations, evaluate_filter_combination
from .optimizer import grid_search_thresholds, optimize_filter_params

__all__ = [
    'simulate_filter',
    'FilterResult',
    'generate_filter_combinations',
    'evaluate_filter_combination',
    'grid_search_thresholds',
    'optimize_filter_params',
]
