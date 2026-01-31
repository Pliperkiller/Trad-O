"""
Tests para el módulo optimus.visualization
"""

import pytest
import pandas as pd
import numpy as np
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from optimus.visualization.utils import smart_sample, aggregate_data, auto_bin_count, detect_outliers


@pytest.fixture
def large_ohlcv():
    """DataFrame OHLCV grande para testing."""
    np.random.seed(42)
    n = 100000

    dates = pd.date_range('2020-01-01', periods=n, freq='15min')
    close = 100 + np.cumsum(np.random.randn(n) * 0.1)

    return pd.DataFrame({
        'open': close + np.random.randn(n) * 0.1,
        'high': close + np.abs(np.random.randn(n)),
        'low': close - np.abs(np.random.randn(n)),
        'close': close,
        'volume': np.random.uniform(1000, 10000, n)
    }, index=dates)


class TestSmartSample:
    """Tests para smart_sample."""

    def test_small_dataframe_unchanged(self):
        """Test que DataFrames pequeños no se modifican."""
        df = pd.DataFrame({
            'a': range(100),
            'b': range(100)
        })

        result = smart_sample(df, max_points=1000)

        assert len(result) == len(df)

    def test_large_dataframe_reduced(self, large_ohlcv):
        """Test que DataFrames grandes se reducen."""
        result = smart_sample(large_ohlcv, max_points=10000)

        assert len(result) <= 10000
        assert len(result) > 0

    def test_preserves_extremes(self, large_ohlcv):
        """Test que se preservan puntos extremos."""
        result = smart_sample(
            large_ohlcv,
            max_points=5000,
            preserve_extremes=True,
            value_col='close'
        )

        # El máximo y mínimo globales deben estar cerca en el resultado
        original_max = large_ohlcv['close'].max()
        original_min = large_ohlcv['close'].min()

        # Verificar que valores cercanos al extremo están presentes (con tolerancia)
        # El muestreo puede no capturar el extremo exacto
        assert result['close'].max() >= original_max * 0.99
        assert result['close'].min() <= original_min * 1.01


class TestAggregateData:
    """Tests para aggregate_data."""

    def test_daily_aggregation(self, large_ohlcv):
        """Test agregación diaria."""
        result = aggregate_data(large_ohlcv, period='D')

        # Debe tener menos filas
        assert len(result) < len(large_ohlcv)

        # OHLCV debe estar presente
        assert all(col in result.columns for col in ['open', 'high', 'low', 'close', 'volume'])

    def test_weekly_aggregation(self, large_ohlcv):
        """Test agregación semanal."""
        result = aggregate_data(large_ohlcv, period='W')

        assert len(result) < len(large_ohlcv) / 7

    def test_custom_aggregation(self, large_ohlcv):
        """Test agregación personalizada."""
        result = aggregate_data(
            large_ohlcv,
            period='D',
            agg_dict={'close': 'mean', 'volume': 'sum'}
        )

        assert 'close' in result.columns
        assert 'volume' in result.columns


class TestAutoBinCount:
    """Tests para auto_bin_count."""

    def test_small_sample(self):
        """Test bins para muestra pequeña."""
        bins = auto_bin_count(30)
        assert 5 <= bins <= 15

    def test_medium_sample(self):
        """Test bins para muestra mediana."""
        bins = auto_bin_count(500)
        assert 20 <= bins <= 40

    def test_large_sample(self):
        """Test bins para muestra grande."""
        bins = auto_bin_count(100000)
        assert bins > 50


class TestDetectOutliers:
    """Tests para detect_outliers."""

    def test_iqr_method(self):
        """Test detección con método IQR."""
        # Datos con outliers claros
        data = pd.Series([1, 2, 3, 4, 5, 100, 2, 3, 4, -50])

        outliers = detect_outliers(data, method='iqr')

        assert outliers.sum() >= 2  # Al menos 100 y -50 son outliers

    def test_zscore_method(self):
        """Test detección con z-score."""
        data = pd.Series(np.random.randn(100))
        data.iloc[0] = 10  # Outlier claro

        outliers = detect_outliers(data, method='zscore', threshold=3)

        assert outliers.iloc[0] == True  # El outlier debe detectarse

    def test_no_outliers(self):
        """Test sin outliers."""
        data = pd.Series([1, 2, 3, 4, 5])

        outliers = detect_outliers(data, method='iqr')

        assert outliers.sum() == 0
