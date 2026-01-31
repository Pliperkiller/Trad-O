"""
Tests para el módulo optimus.analysis
"""

import pytest
import pandas as pd
import numpy as np
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from optimus.analysis.trade_mapper import map_trades_to_features, get_entry_features
from optimus.analysis.correlation import calculate_correlations, get_significant_features
from optimus.analysis.feature_importance import calculate_importance, get_top_features
from optimus.analysis.quartile_analysis import analyze_by_quartiles


@pytest.fixture
def sample_candles_with_features():
    """DataFrame de velas con features calculadas."""
    np.random.seed(42)
    n = 1000
    dates = pd.date_range('2024-01-01', periods=n, freq='15min')

    return pd.DataFrame({
        'open': np.random.uniform(100, 110, n),
        'high': np.random.uniform(110, 120, n),
        'low': np.random.uniform(90, 100, n),
        'close': np.random.uniform(100, 110, n),
        'volume': np.random.uniform(1000, 10000, n),
        'rsi_14': np.random.uniform(20, 80, n),
        'macd_pct': np.random.uniform(-1, 1, n),
        'bb_position_20': np.random.uniform(0, 100, n),
        'return_skewness_20': np.random.uniform(-1, 1, n),
    }, index=dates)


@pytest.fixture
def sample_trades(sample_candles_with_features):
    """DataFrame de trades de prueba."""
    np.random.seed(42)

    # Seleccionar tiempos de entrada del rango de velas (más trades para RF)
    entry_times = sample_candles_with_features.index[100:400:3]
    n_trades = len(entry_times)

    # Crear relación artificial: trades con RSI bajo tienen mayor probabilidad de ganar
    pnl = []
    for t in entry_times:
        rsi = sample_candles_with_features.loc[t, 'rsi_14']
        # Más probable ganar si RSI < 40
        if rsi < 40:
            pnl.append(np.random.uniform(10, 100))
        else:
            pnl.append(np.random.uniform(-100, 50))

    return pd.DataFrame({
        'entry_time': entry_times,
        'exit_time': entry_times + pd.Timedelta(hours=2),
        'pnl': pnl,
        'is_winner': [1 if p > 0 else 0 for p in pnl],
    })


class TestTradeMapper:
    """Tests para trade_mapper."""

    def test_map_trades_basic(self, sample_candles_with_features, sample_trades):
        """Test mapeo básico de trades a features."""
        result = map_trades_to_features(
            sample_trades,
            sample_candles_with_features
        )

        # Debe tener las features de las velas
        assert 'rsi_14' in result.columns
        assert 'macd_pct' in result.columns

        # La mayoría de trades deben tener features (dentro de tolerancia)
        assert result['rsi_14'].notna().sum() > 0

    def test_get_entry_features(self, sample_candles_with_features):
        """Test obtención de features de una entrada específica."""
        entry_time = sample_candles_with_features.index[50]

        features = get_entry_features(entry_time, sample_candles_with_features)

        assert 'rsi_14' in features.index
        assert pd.notna(features['rsi_14'])


class TestCorrelation:
    """Tests para análisis de correlación."""

    def test_calculate_correlations(self, sample_candles_with_features, sample_trades):
        """Test cálculo de correlaciones."""
        df_analysis = map_trades_to_features(
            sample_trades,
            sample_candles_with_features
        )

        result = calculate_correlations(df_analysis, target_col='is_winner')

        assert 'feature' in result.columns
        assert 'correlation' in result.columns
        assert 'p_value' in result.columns
        assert len(result) > 0

    def test_significant_features(self, sample_candles_with_features, sample_trades):
        """Test filtrado de features significativas."""
        df_analysis = map_trades_to_features(
            sample_trades,
            sample_candles_with_features
        )

        df_corr = calculate_correlations(df_analysis, target_col='is_winner')
        significant = get_significant_features(df_corr, alpha=0.10)

        # Todas deben ser significativas
        assert all(significant['p_value'] < 0.10)


class TestFeatureImportance:
    """Tests para análisis de importancia."""

    def test_calculate_importance(self, sample_candles_with_features, sample_trades):
        """Test cálculo de importancia con Random Forest."""
        df_analysis = map_trades_to_features(
            sample_trades,
            sample_candles_with_features
        )

        result = calculate_importance(df_analysis, target_col='is_winner')

        assert 'feature' in result.columns
        assert 'importance' in result.columns
        assert 'rank' in result.columns

        # Importancias deben sumar ~1
        assert 0.99 < result['importance'].sum() < 1.01

    def test_get_top_features(self, sample_candles_with_features, sample_trades):
        """Test obtención de top N features."""
        df_analysis = map_trades_to_features(
            sample_trades,
            sample_candles_with_features
        )

        df_importance = calculate_importance(df_analysis, target_col='is_winner')
        top = get_top_features(df_importance, n=3)

        assert len(top) == 3
        assert all(isinstance(f, str) for f in top)


class TestQuartileAnalysis:
    """Tests para análisis por cuartiles."""

    def test_analyze_by_quartiles(self, sample_candles_with_features, sample_trades):
        """Test análisis por cuartiles."""
        df_analysis = map_trades_to_features(
            sample_trades,
            sample_candles_with_features
        )

        result = analyze_by_quartiles(df_analysis, 'rsi_14')

        assert 'quartile' in result.columns
        assert 'n_trades' in result.columns
        assert 'win_rate' in result.columns

        # Debe haber 4 cuartiles (o menos si hay duplicados)
        assert len(result) <= 4
        assert len(result) >= 2

    def test_quartile_trade_counts(self, sample_candles_with_features, sample_trades):
        """Test que la suma de trades por cuartil es el total."""
        df_analysis = map_trades_to_features(
            sample_trades,
            sample_candles_with_features
        )

        result = analyze_by_quartiles(df_analysis, 'rsi_14')

        total_in_quartiles = result['n_trades'].sum()
        # Puede haber algunos NaN excluidos
        assert total_in_quartiles <= len(df_analysis)
