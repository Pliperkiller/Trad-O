"""
Performance Analysis Module

This module provides comprehensive performance analysis for trading strategies:
- PerformanceAnalyzer: Calculates 36+ quantitative metrics
- PerformanceVisualizer: Generates dashboards and advanced charts

The module is organized into submodules:
- metrics/: Individual metric calculation functions by category
- analyzer.py: Main PerformanceAnalyzer class
- visualizer.py: PerformanceVisualizer class for charts

Example usage:
--------------
from strategytrader.performance import PerformanceAnalyzer, PerformanceVisualizer

analyzer = PerformanceAnalyzer(
    equity_curve=strategy.equity_curve,
    trades=pd.DataFrame(strategy.closed_trades),
    initial_capital=10000
)

metrics = analyzer.calculate_all_metrics()
analyzer.print_report()

visualizer = PerformanceVisualizer(analyzer)
visualizer.plot_comprehensive_dashboard()
"""

from .analyzer import PerformanceAnalyzer
from .visualizer import PerformanceVisualizer

__all__ = [
    'PerformanceAnalyzer',
    'PerformanceVisualizer',
]
