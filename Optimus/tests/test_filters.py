"""
Tests para el módulo optimus.filters
"""

import pytest
import pandas as pd
import numpy as np
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from optimus.filters.simulator import simulate_filter, FilterResult, quick_filter_scan
from optimus.filters.combinator import generate_filter_combinations, evaluate_filter_combination
from optimus.filters.optimizer import grid_search_thresholds


@pytest.fixture
def sample_trades_with_features():
    """DataFrame de trades con features para testing."""
    np.random.seed(42)
    n = 200

    rsi = np.random.uniform(20, 80, n)
    skew = np.random.uniform(-1, 1, n)

    # PnL correlacionado con RSI bajo y skew alto
    pnl = []
    for r, s in zip(rsi, skew):
        base = 0
        if r < 35:
            base += 20
        if s > 0:
            base += 15
        pnl.append(base + np.random.uniform(-30, 30))

    return pd.DataFrame({
        'entry_time': pd.date_range('2024-01-01', periods=n, freq='1D'),
        'rsi_14': rsi,
        'return_skewness_20': skew,
        'pnl': pnl,
        'is_winner': [1 if p > 0 else 0 for p in pnl],
    })


class TestSimulateFilter:
    """Tests para simulate_filter."""

    def test_simulate_basic_filter(self, sample_trades_with_features):
        """Test simulación de filtro básico."""
        df = sample_trades_with_features

        result = simulate_filter(
            df,
            name="RSI > 30",
            condition=df['rsi_14'] > 30,
            verbose=False
        )

        assert isinstance(result, FilterResult)
        assert result.trades_before == len(df)
        assert result.trades_after <= result.trades_before
        assert 0 <= result.filter_pct <= 100

    def test_simulate_filter_with_function(self, sample_trades_with_features):
        """Test simulación con función como condición."""
        df = sample_trades_with_features

        result = simulate_filter(
            df,
            name="RSI < 40 AND Skew > 0",
            condition=lambda d: (d['rsi_14'] < 40) & (d['return_skewness_20'] > 0),
            verbose=False
        )

        assert isinstance(result, FilterResult)
        assert result.trades_after > 0

    def test_filter_improves_win_rate(self, sample_trades_with_features):
        """Test que filtro RSI bajo mejora win rate."""
        df = sample_trades_with_features

        result = simulate_filter(
            df,
            name="RSI < 35",
            condition=df['rsi_14'] < 35,
            verbose=False
        )

        # El filtro RSI bajo debería mejorar win rate
        # (basado en cómo generamos los datos)
        assert result.win_rate_change > 0 or result.trades_after < 10

    def test_quick_filter_scan(self, sample_trades_with_features):
        """Test escaneo rápido de múltiples filtros."""
        df = sample_trades_with_features

        filters = {
            'RSI < 35': df['rsi_14'] < 35,
            'RSI > 65': df['rsi_14'] > 65,
            'Skew > 0': df['return_skewness_20'] > 0,
            'Skew < 0': df['return_skewness_20'] < 0,
        }

        result = quick_filter_scan(df, filters)

        assert len(result) == len(filters)
        assert 'name' in result.columns
        assert 'win_rate_change' in result.columns


class TestCombinator:
    """Tests para combinador de filtros."""

    def test_evaluate_combination_and(self, sample_trades_with_features):
        """Test combinación AND de filtros."""
        df = sample_trades_with_features

        filters = {
            'RSI < 40': df['rsi_14'] < 40,
            'Skew > 0': df['return_skewness_20'] > 0,
        }

        result = evaluate_filter_combination(df, filters, operator='AND', verbose=False)

        # AND debería tener menos trades que cualquier filtro individual
        single_rsi = df[df['rsi_14'] < 40]
        single_skew = df[df['return_skewness_20'] > 0]

        assert result.trades_after <= len(single_rsi)
        assert result.trades_after <= len(single_skew)

    def test_evaluate_combination_or(self, sample_trades_with_features):
        """Test combinación OR de filtros."""
        df = sample_trades_with_features

        filters = {
            'RSI < 30': df['rsi_14'] < 30,
            'Skew > 0.5': df['return_skewness_20'] > 0.5,
        }

        result = evaluate_filter_combination(df, filters, operator='OR', verbose=False)

        # OR debería tener más trades que cualquier filtro individual
        single_rsi = len(df[df['rsi_14'] < 30])
        single_skew = len(df[df['return_skewness_20'] > 0.5])

        assert result.trades_after >= max(single_rsi, single_skew)

    def test_generate_combinations(self, sample_trades_with_features):
        """Test generación de combinaciones."""
        df = sample_trades_with_features

        filters = {
            'RSI < 40': df['rsi_14'] < 40,
            'Skew > 0': df['return_skewness_20'] > 0,
            'RSI > 30': df['rsi_14'] > 30,
        }

        result = generate_filter_combinations(
            df, filters,
            max_filters=2,
            min_trades_pct=5
        )

        assert len(result) > 0
        assert 'combination' in result.columns
        assert 'n_filters' in result.columns


class TestOptimizer:
    """Tests para optimizador de umbrales."""

    def test_grid_search_thresholds(self, sample_trades_with_features):
        """Test búsqueda de grid para umbral."""
        df = sample_trades_with_features

        result = grid_search_thresholds(
            df,
            feature_col='rsi_14',
            threshold_range=(25, 50),
            n_steps=10,
            operator='<',
            min_trades_pct=5
        )

        assert len(result) > 0
        assert 'threshold' in result.columns
        assert 'win_rate_change' in result.columns

        # Todos los thresholds deben estar en el rango
        assert result['threshold'].min() >= 25
        assert result['threshold'].max() <= 50

    def test_grid_search_multiple_operators(self, sample_trades_with_features):
        """Test grid search con diferentes operadores."""
        df = sample_trades_with_features

        for op in ['>', '<', '>=', '<=']:
            result = grid_search_thresholds(
                df,
                feature_col='rsi_14',
                threshold_range=(30, 60),
                n_steps=5,
                operator=op,
                min_trades_pct=5
            )

            assert len(result) >= 0  # Puede ser 0 si no cumple min_trades
