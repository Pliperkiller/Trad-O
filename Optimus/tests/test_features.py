"""
Tests para el módulo optimus.features
"""

import pytest
import pandas as pd
import numpy as np
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from optimus.features.calculator import add_all_features, get_feature_names
from optimus.features.categories.momentum import add_momentum_features
from optimus.features.categories.volatility import add_volatility_features
from optimus.features.categories.trend import add_trend_features


@pytest.fixture
def sample_ohlcv():
    """DataFrame OHLCV de prueba."""
    np.random.seed(42)
    n = 500

    # Generar precios simulados con tendencia
    close = 100 + np.cumsum(np.random.randn(n) * 0.5)
    high = close + np.abs(np.random.randn(n))
    low = close - np.abs(np.random.randn(n))
    open_price = close + np.random.randn(n) * 0.3

    return pd.DataFrame({
        'open': open_price,
        'high': high,
        'low': low,
        'close': close,
        'volume': np.random.uniform(1000, 10000, n)
    }, index=pd.date_range('2024-01-01', periods=n, freq='15min'))


class TestAddAllFeatures:
    """Tests para add_all_features."""

    def test_add_all_features_basic(self, sample_ohlcv):
        """Test cálculo de todas las features."""
        result = add_all_features(sample_ohlcv)

        # Verificar que se agregaron columnas
        assert len(result.columns) > len(sample_ohlcv.columns)

        # Verificar que no hay infinitos
        numeric_cols = result.select_dtypes(include=[np.number]).columns
        assert not np.isinf(result[numeric_cols]).any().any()

    def test_add_specific_categories(self, sample_ohlcv):
        """Test cálculo de categorías específicas."""
        result = add_all_features(sample_ohlcv, categories=['momentum', 'volatility'])

        # Debe tener RSI (momentum) y ATR (volatility)
        assert any('rsi' in col for col in result.columns)
        assert any('atr' in col for col in result.columns)

        # No debe tener Ichimoku (trend)
        assert not any('ichimoku' in col for col in result.columns)

    def test_inplace_returns_new_df(self, sample_ohlcv):
        """Test que inplace=True retorna DataFrame con features."""
        original_cols = len(sample_ohlcv.columns)

        result = add_all_features(sample_ohlcv, inplace=True)

        # Debe retornar DataFrame con features agregadas
        assert len(result.columns) > original_cols
        # Las columnas originales deben estar
        assert all(col in result.columns for col in ['open', 'high', 'low', 'close', 'volume'])

    def test_invalid_category_raises(self, sample_ohlcv):
        """Test error con categoría inválida."""
        with pytest.raises(ValueError, match="Categorías no válidas"):
            add_all_features(sample_ohlcv, categories=['invalid_category'])


class TestMomentumFeatures:
    """Tests para indicadores de momentum."""

    def test_rsi_range(self, sample_ohlcv):
        """Test que RSI está en rango 0-100."""
        result = add_momentum_features(sample_ohlcv)

        for col in result.columns:
            if 'rsi' in col:
                valid_values = result[col].dropna()
                assert valid_values.min() >= 0
                assert valid_values.max() <= 100

    def test_stochastic_range(self, sample_ohlcv):
        """Test que Stochastic está en rango 0-100."""
        result = add_momentum_features(sample_ohlcv)

        for col in result.columns:
            if 'stoch' in col:
                valid_values = result[col].dropna()
                assert valid_values.min() >= 0
                assert valid_values.max() <= 100

    def test_williams_r_range(self, sample_ohlcv):
        """Test que Williams %R está en rango -100 a 0."""
        result = add_momentum_features(sample_ohlcv)

        for col in result.columns:
            if 'williams' in col:
                valid_values = result[col].dropna()
                assert valid_values.min() >= -100
                assert valid_values.max() <= 0


class TestVolatilityFeatures:
    """Tests para indicadores de volatilidad."""

    def test_atr_positive(self, sample_ohlcv):
        """Test que ATR es siempre positivo."""
        result = add_volatility_features(sample_ohlcv)

        for col in result.columns:
            if 'atr' in col and 'pct' in col:
                valid_values = result[col].dropna()
                assert (valid_values >= 0).all()

    def test_bb_position_range(self, sample_ohlcv):
        """Test que posición en Bollinger está aproximadamente en 0-100."""
        result = add_volatility_features(sample_ohlcv)

        for col in result.columns:
            if 'bb_position' in col:
                valid_values = result[col].dropna()
                # Puede salir del rango cuando el precio está fuera de las bandas
                assert valid_values.median() > 0
                assert valid_values.median() < 100


class TestTrendFeatures:
    """Tests para indicadores de tendencia."""

    def test_ema_deviation_exists(self, sample_ohlcv):
        """Test que se calculan desviaciones de EMA."""
        result = add_trend_features(sample_ohlcv)

        ema_dev_cols = [col for col in result.columns if 'ema' in col and 'dev' in col]
        assert len(ema_dev_cols) > 0

    def test_supertrend_direction(self, sample_ohlcv):
        """Test que supertrend direction es 1 o -1."""
        result = add_trend_features(sample_ohlcv)

        if 'supertrend_direction' in result.columns:
            valid_values = result['supertrend_direction'].dropna()
            assert all(v in [1, -1] for v in valid_values)


class TestGetFeatureNames:
    """Tests para get_feature_names."""

    def test_get_names_from_dataframe(self, sample_ohlcv):
        """Test extracción de nombres de DataFrame con features."""
        df_with_features = add_all_features(sample_ohlcv)
        names = get_feature_names(df_with_features)

        # No debe incluir columnas base
        assert 'open' not in names
        assert 'close' not in names
        assert 'volume' not in names

        # Debe incluir indicadores
        assert any('rsi' in name for name in names)

    def test_get_names_by_category(self):
        """Test obtención de nombres por categoría."""
        names = get_feature_names(categories=['momentum'])

        assert any('rsi' in name for name in names)
        assert not any('atr' in name for name in names)
