"""
Tests para el módulo optimus.data
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import os

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from optimus.data.loader import load_candles, load_trades, validate_data


class TestLoadCandles:
    """Tests para load_candles."""

    def test_load_valid_csv(self, tmp_path):
        """Test carga de CSV válido."""
        # Crear CSV de prueba
        csv_path = tmp_path / "test_candles.csv"
        dates = pd.date_range('2024-01-01', periods=100, freq='15min')
        df = pd.DataFrame({
            'timestamp': dates,
            'open': np.random.uniform(100, 110, 100),
            'high': np.random.uniform(110, 120, 100),
            'low': np.random.uniform(90, 100, 100),
            'close': np.random.uniform(100, 110, 100),
            'volume': np.random.uniform(1000, 10000, 100)
        })
        df.to_csv(csv_path, index=False)

        # Cargar
        result = load_candles(csv_path)

        assert len(result) == 100
        assert isinstance(result.index, pd.DatetimeIndex)
        assert all(col in result.columns for col in ['open', 'high', 'low', 'close', 'volume'])

    def test_load_nonexistent_file(self):
        """Test error al cargar archivo inexistente."""
        with pytest.raises(FileNotFoundError):
            load_candles('/nonexistent/path.csv')

    def test_load_missing_columns(self, tmp_path):
        """Test error cuando faltan columnas requeridas."""
        csv_path = tmp_path / "incomplete.csv"
        df = pd.DataFrame({
            'timestamp': pd.date_range('2024-01-01', periods=10),
            'open': [1.0] * 10,
            'close': [1.0] * 10,
            # Falta high, low, volume
        })
        df.to_csv(csv_path, index=False)

        with pytest.raises(ValueError, match="Columnas faltantes"):
            load_candles(csv_path)


class TestLoadTrades:
    """Tests para load_trades."""

    def test_load_valid_trades(self, tmp_path):
        """Test carga de trades válidos."""
        csv_path = tmp_path / "test_trades.csv"
        df = pd.DataFrame({
            'entry_time': pd.date_range('2024-01-01', periods=20, freq='1D'),
            'exit_time': pd.date_range('2024-01-02', periods=20, freq='1D'),
            'pnl': np.random.uniform(-100, 100, 20),
            'entry_price': np.random.uniform(100, 110, 20),
            'exit_price': np.random.uniform(100, 110, 20),
        })
        df.to_csv(csv_path, index=False)

        result = load_trades(csv_path)

        assert len(result) == 20
        assert 'is_winner' in result.columns
        assert pd.api.types.is_datetime64_any_dtype(result['entry_time'])

    def test_auto_create_is_winner(self, tmp_path):
        """Test creación automática de is_winner."""
        csv_path = tmp_path / "trades.csv"
        df = pd.DataFrame({
            'entry_time': ['2024-01-01', '2024-01-02', '2024-01-03'],
            'pnl': [100, -50, 75],
        })
        df.to_csv(csv_path, index=False)

        result = load_trades(csv_path)

        assert 'is_winner' in result.columns
        assert result['is_winner'].tolist() == [1, 0, 1]


class TestValidateData:
    """Tests para validate_data."""

    def test_valid_data(self):
        """Test validación de datos compatibles."""
        dates = pd.date_range('2024-01-01', periods=1000, freq='15min')
        df_candles = pd.DataFrame({
            'open': [1.0] * 1000,
            'high': [1.1] * 1000,
            'low': [0.9] * 1000,
            'close': [1.0] * 1000,
            'volume': [100] * 1000,
        }, index=dates)

        trade_dates = dates[100:200:10]  # Trades dentro del rango
        df_trades = pd.DataFrame({
            'entry_time': trade_dates,
            'pnl': np.random.uniform(-10, 10, len(trade_dates)),
        })

        result = validate_data(df_candles, df_trades)

        assert result['valid'] is True
        assert result['trades_in_range'] == len(trade_dates)
        assert result['trades_outside'] == 0

    def test_trades_outside_range(self):
        """Test detección de trades fuera de rango."""
        dates = pd.date_range('2024-01-01', periods=100, freq='15min')
        df_candles = pd.DataFrame({
            'open': [1.0] * 100,
            'high': [1.1] * 100,
            'low': [0.9] * 100,
            'close': [1.0] * 100,
            'volume': [100] * 100,
        }, index=dates)

        # Trades fuera del rango
        df_trades = pd.DataFrame({
            'entry_time': pd.date_range('2025-01-01', periods=5, freq='1D'),
            'pnl': [10] * 5,
        })

        result = validate_data(df_candles, df_trades)

        assert result['trades_outside'] == 5
        assert len(result['warnings']) > 0
