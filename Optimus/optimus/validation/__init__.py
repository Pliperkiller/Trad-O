"""
Módulo de validación de estrategias.
"""

from .walk_forward import (
    walk_forward_validation,
    evaluate_walk_forward,
    WalkForwardResult
)
from .regime_analysis import (
    classify_regime,
    analyze_by_regime,
    plot_regime_performance
)
from .meta_optimizer import (
    meta_optimize_windows,
    expanding_walk_forward,
    compare_rolling_vs_expanding
)

__all__ = [
    'walk_forward_validation',
    'evaluate_walk_forward',
    'WalkForwardResult',
    'classify_regime',
    'analyze_by_regime',
    'plot_regime_performance',
    'meta_optimize_windows',
    'expanding_walk_forward',
    'compare_rolling_vs_expanding',
]
