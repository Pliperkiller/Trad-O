"""
Estrategias de trading disponibles.

Para agregar una nueva estrategia:
1. Crear un archivo .py en esta carpeta
2. Heredar de TradingStrategy
3. Implementar calculate_indicators() y generate_signals()
4. Importar la estrategia en este __init__.py
5. Registrarla en backtest_api.py
"""

from .ma_crossover import MovingAverageCrossoverStrategy
from .trend_following_ema import TrendFollowingEMAStrategy
from .mean_reversion_lr import MeanReversionLinearRegressionStrategy
from .mean_reversion_lr_long import MeanReversionLRLongOnlyStrategy
from .mean_reversion_bb_rsi import MeanReversionBBRSIStrategy
from .trend_following_multi import TrendFollowingMultiStrategy
from .ml_trend_following import MLTrendFollowingStrategy
from .mlrsi_long import MLRSILongStrategy
from .mlrsi_long_trailingcallback import MLRSILongTrailingCallbackStrategy
from .mlrsi_short_trailingcallback import MLRSIShortTrailingCallbackStrategy
from .rsi_long_parcialtrailing import RSILongParcialTrailingStrategy
from .rsi_long_parcialtrailing_filtered import RSILongParcialTrailingFilteredStrategy

__all__ = [
    'MovingAverageCrossoverStrategy',
    'TrendFollowingEMAStrategy',
    'MeanReversionLinearRegressionStrategy',
    'MeanReversionLRLongOnlyStrategy',
    'MeanReversionBBRSIStrategy',
    'TrendFollowingMultiStrategy',
    'MLTrendFollowingStrategy',
    'MLRSILongStrategy',
    'MLRSILongTrailingCallbackStrategy',
    'MLRSIShortTrailingCallbackStrategy',
    'RSILongParcialTrailingStrategy',
    'RSILongParcialTrailingFilteredStrategy',
]
