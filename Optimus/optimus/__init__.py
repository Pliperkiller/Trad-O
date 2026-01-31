"""
Optimus - Framework para Optimización de Estrategias de Trading

Este framework encapsula el proceso completo de optimización de estrategias:
- Carga y descarga de datos OHLCV
- Feature engineering con 100+ indicadores
- Análisis estadístico de trades
- Diseño y combinación de filtros
- Validación walk-forward
- Visualización de resultados

Uso típico:
    from optimus.data import load_candles, load_trades
    from optimus.features import add_all_features
    from optimus.analysis import map_trades_to_features, calculate_correlations
    from optimus.filters import simulate_filter
    from optimus.validation import walk_forward_validation
"""

__version__ = "0.1.0"
