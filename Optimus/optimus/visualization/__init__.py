"""
Módulo de visualización para análisis de trading.
"""

from .diagnostic import (
    plot_pnl_distribution,
    plot_cumulative_pnl,
    plot_monthly_performance,
    plot_close_reasons,
    plot_diagnostic_dashboard
)
from .heatmaps import (
    plot_parameter_heatmap,
    plot_time_heatmap
)
from .reports import (
    generate_optimization_report,
    print_summary_table
)
from .utils import smart_sample, aggregate_data

__all__ = [
    'plot_pnl_distribution',
    'plot_cumulative_pnl',
    'plot_monthly_performance',
    'plot_close_reasons',
    'plot_diagnostic_dashboard',
    'plot_parameter_heatmap',
    'plot_time_heatmap',
    'generate_optimization_report',
    'print_summary_table',
    'smart_sample',
    'aggregate_data',
]
