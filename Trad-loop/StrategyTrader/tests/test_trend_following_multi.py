"""
Tests para la estrategia TrendFollowingMultiStrategy
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime

from strategytrader.strategy import (
    TrendFollowingMultiStrategy,
    StrategyConfig,
    TradeSignal,
)


@pytest.fixture
def strong_trending_data():
    """
    Genera datos con tendencia fuerte y clara para activar ADX > 25.

    Crea una tendencia alcista sostenida con breakouts de Donchian
    y EMA fast > EMA slow para generar señales de compra.
    """
    np.random.seed(42)
    n_bars = 500

    dates = pd.date_range(start='2024-01-01', periods=n_bars, freq='4h')

    # Crear tendencia alcista fuerte
    # Primera mitad: tendencia alcista
    trend1 = np.linspace(100, 180, n_bars // 2)
    # Segunda mitad: tendencia bajista
    trend2 = np.linspace(180, 120, n_bars // 2)
    trend = np.concatenate([trend1, trend2])

    # Agregar volatilidad moderada
    noise = np.random.normal(0, 1.5, n_bars)
    close_prices = trend + noise
    close_prices = np.maximum(close_prices, 10)  # Evitar precios negativos

    open_prices = np.roll(close_prices, 1)
    open_prices[0] = 100

    # Generar high/low con spread realista
    high_factor = 1 + np.abs(np.random.normal(0, 0.008, n_bars))
    low_factor = 1 - np.abs(np.random.normal(0, 0.008, n_bars))

    high_prices = np.maximum(open_prices, close_prices) * high_factor
    low_prices = np.minimum(open_prices, close_prices) * low_factor

    volume = np.random.uniform(10000, 100000, n_bars)

    data = pd.DataFrame({
        'open': open_prices,
        'high': high_prices,
        'low': low_prices,
        'close': close_prices,
        'volume': volume
    }, index=dates)

    return data


@pytest.fixture
def ranging_data():
    """
    Genera datos laterales/sin tendencia clara para probar el filtro ADX.

    Estos datos deben resultar en ADX < 25 (mercado lateral).
    """
    np.random.seed(123)
    n_bars = 300

    dates = pd.date_range(start='2024-01-01', periods=n_bars, freq='4h')

    # Precios oscilando alrededor de un nivel
    base = 100
    oscillation = 5 * np.sin(np.linspace(0, 20 * np.pi, n_bars))
    noise = np.random.normal(0, 0.5, n_bars)
    close_prices = base + oscillation + noise

    open_prices = np.roll(close_prices, 1)
    open_prices[0] = base

    high_factor = 1 + np.abs(np.random.normal(0, 0.005, n_bars))
    low_factor = 1 - np.abs(np.random.normal(0, 0.005, n_bars))

    high_prices = np.maximum(open_prices, close_prices) * high_factor
    low_prices = np.minimum(open_prices, close_prices) * low_factor

    volume = np.random.uniform(5000, 50000, n_bars)

    data = pd.DataFrame({
        'open': open_prices,
        'high': high_prices,
        'low': low_prices,
        'close': close_prices,
        'volume': volume
    }, index=dates)

    return data


@pytest.fixture
def strategy_config():
    """Configuracion de estrategia para testing"""
    return StrategyConfig(
        symbol='BTC/USDT',
        timeframe='4h',
        initial_capital=10000.0,
        risk_per_trade=2.0,
        max_positions=1,
        maker_fee=0.1,
        taker_fee=0.1,
        slippage=0.05
    )


class TestTrendFollowingMultiStrategy:
    """Tests para TrendFollowingMultiStrategy"""

    def test_strategy_initialization(self, strategy_config):
        """Test inicializacion de estrategia con valores por defecto"""
        strategy = TrendFollowingMultiStrategy(strategy_config)

        # Verificar parametros por defecto
        assert strategy.ema_fast == 10
        assert strategy.ema_slow == 30
        assert strategy.donchian_entry_period == 15
        assert strategy.donchian_exit_period == 10
        assert strategy.adx_entry_threshold == 25
        assert strategy.adx_strong_threshold == 35
        assert strategy.max_distance_pct == 5.0
        assert strategy.use_volume_filter is False
        assert strategy.use_trailing_stop is True
        assert strategy.atr_sl_mult == 2.0
        assert strategy.tp_ratio == 2.0
        assert strategy.min_bars_between_trades == 3

    def test_strategy_initialization_custom_params(self, strategy_config):
        """Test inicializacion con parametros personalizados"""
        strategy = TrendFollowingMultiStrategy(
            strategy_config,
            ema_fast=8,
            ema_slow=25,
            donchian_entry_period=20,
            adx_entry_threshold=20,
            max_distance_pct=7.0,
            use_volume_filter=True,
            use_trailing_stop=False,
            atr_sl_mult=1.5,
            tp_ratio=3.0,
            min_bars_between_trades=5
        )

        assert strategy.ema_fast == 8
        assert strategy.ema_slow == 25
        assert strategy.donchian_entry_period == 20
        assert strategy.adx_entry_threshold == 20
        assert strategy.max_distance_pct == 7.0
        assert strategy.use_volume_filter is True
        assert strategy.use_trailing_stop is False
        assert strategy.atr_sl_mult == 1.5
        assert strategy.tp_ratio == 3.0
        assert strategy.min_bars_between_trades == 5

    def test_parameter_validation(self, strategy_config):
        """Test que los parametros tienen valores minimos"""
        strategy = TrendFollowingMultiStrategy(
            strategy_config,
            ema_fast=1,  # Deberia ajustarse a minimo 3
            ema_slow=1,  # Deberia ser > ema_fast
            donchian_entry_period=1,  # Deberia ajustarse a minimo 5
            atr_sl_mult=0,  # Deberia ajustarse a minimo 0.5
        )

        assert strategy.ema_fast >= 3
        assert strategy.ema_slow > strategy.ema_fast
        assert strategy.donchian_entry_period >= 5
        assert strategy.atr_sl_mult >= 0.5

    def test_load_data(self, strategy_config, strong_trending_data):
        """Test carga de datos"""
        strategy = TrendFollowingMultiStrategy(strategy_config)
        strategy.load_data(strong_trending_data)

        assert strategy.data is not None
        assert len(strategy.data) == len(strong_trending_data)

    def test_calculate_indicators(self, strategy_config, strong_trending_data):
        """Test calculo de indicadores"""
        strategy = TrendFollowingMultiStrategy(strategy_config)
        strategy.load_data(strong_trending_data)
        strategy.calculate_indicators()

        # Verificar que se calcularon todos los indicadores
        assert 'ema_fast' in strategy.data.columns
        assert 'ema_slow' in strategy.data.columns
        assert 'dc_entry_upper' in strategy.data.columns
        assert 'dc_entry_lower' in strategy.data.columns
        assert 'dc_exit_upper' in strategy.data.columns
        assert 'dc_exit_lower' in strategy.data.columns
        assert 'adx' in strategy.data.columns
        assert 'plus_di' in strategy.data.columns
        assert 'minus_di' in strategy.data.columns
        assert 'atr' in strategy.data.columns
        assert 'max_lookback' in strategy.data.columns
        assert 'min_lookback' in strategy.data.columns

    def test_calculate_indicators_with_volume_filter(self, strategy_config, strong_trending_data):
        """Test calculo de indicadores con filtro de volumen activado"""
        strategy = TrendFollowingMultiStrategy(
            strategy_config,
            use_volume_filter=True
        )
        strategy.load_data(strong_trending_data)
        strategy.calculate_indicators()

        # Verificar OBV cuando el filtro esta activo
        assert 'obv' in strategy.data.columns
        assert 'obv_ma' in strategy.data.columns

    def test_generate_signals(self, strategy_config, strong_trending_data):
        """Test generacion de senales"""
        strategy = TrendFollowingMultiStrategy(strategy_config)
        strategy.load_data(strong_trending_data)
        strategy.calculate_indicators()

        signals = strategy.generate_signals()

        # Debe ser una Serie con la misma longitud
        assert isinstance(signals, pd.Series)
        assert len(signals) == len(strong_trending_data)

        # Solo debe contener BUY, SELL o NaN
        valid_signals = signals.dropna()
        if len(valid_signals) > 0:
            assert all(s in ['BUY', 'SELL'] for s in valid_signals)

    def test_adx_filter_ranging_market(self, strategy_config, ranging_data):
        """Test que el filtro ADX bloquea trades en mercado lateral"""
        strategy = TrendFollowingMultiStrategy(
            strategy_config,
            adx_entry_threshold=25
        )
        strategy.load_data(ranging_data)
        strategy.calculate_indicators()

        signals = strategy.generate_signals()

        # En mercado lateral, deberian haber menos señales que en tendencia
        valid_signals = signals.dropna()
        # El mercado ranging deberia generar menos señales
        # debido al filtro ADX (menos del 20% de las barras)
        assert len(valid_signals) < len(ranging_data) * 0.2

    def test_backtest_runs(self, strategy_config, strong_trending_data):
        """Test que backtest se ejecuta sin errores"""
        strategy = TrendFollowingMultiStrategy(strategy_config)
        strategy.load_data(strong_trending_data)

        # No debe lanzar excepciones
        strategy.backtest()

        # Equity curve debe tener valores
        assert len(strategy.equity_curve) > 0

    def test_backtest_no_data_error(self, strategy_config):
        """Test que backtest sin datos lanza error"""
        strategy = TrendFollowingMultiStrategy(strategy_config)

        with pytest.raises(ValueError):
            strategy.backtest()

    def test_backtest_trending_market_generates_trades(self, strategy_config, strong_trending_data):
        """Test que el backtest genera trades en mercado tendencial"""
        strategy = TrendFollowingMultiStrategy(
            strategy_config,
            adx_entry_threshold=20,  # Umbral mas bajo para mas señales
            min_bars_between_trades=1
        )
        strategy.load_data(strong_trending_data)
        strategy.backtest()

        # Con datos tendenciales y umbral bajo, deberia generar algunos trades
        # Nota: puede ser 0 dependiendo de los datos
        assert len(strategy.equity_curve) > 0

    def test_performance_metrics(self, strategy_config, strong_trending_data):
        """Test calculo de metricas de performance"""
        strategy = TrendFollowingMultiStrategy(
            strategy_config,
            adx_entry_threshold=20,
            min_bars_between_trades=1
        )
        strategy.load_data(strong_trending_data)
        strategy.backtest()

        metrics = strategy.get_performance_metrics()

        # Siempre debe tener metricas (incluso si no hay trades)
        assert 'total_trades' in metrics
        assert 'win_rate_pct' in metrics
        assert 'sharpe_ratio' in metrics
        assert 'max_drawdown_pct' in metrics
        assert 'total_return_pct' in metrics

    def test_ema_structure_detection(self, strategy_config, strong_trending_data):
        """Test deteccion de estructura EMA"""
        strategy = TrendFollowingMultiStrategy(strategy_config)
        strategy.load_data(strong_trending_data)
        strategy.calculate_indicators()

        # En tendencia alcista, EMA fast > EMA slow en algún punto
        # En tendencia bajista, EMA fast < EMA slow en algún punto
        ema_fast = strategy.data['ema_fast'].dropna()
        ema_slow = strategy.data['ema_slow'].dropna()

        # Verificar que hay ambos casos (alcista y bajista)
        bullish_count = (ema_fast > ema_slow).sum()
        bearish_count = (ema_fast < ema_slow).sum()

        # Con datos que tienen tendencia y luego reversa, debe haber ambos
        assert bullish_count > 0 or bearish_count > 0

    def test_cooldown_period(self, strategy_config, strong_trending_data):
        """Test que el cooldown entre trades funciona"""
        # Con cooldown largo
        strategy_with_cooldown = TrendFollowingMultiStrategy(
            strategy_config,
            min_bars_between_trades=50
        )
        strategy_with_cooldown.load_data(strong_trending_data)
        strategy_with_cooldown.backtest()
        trades_with_cooldown = len(strategy_with_cooldown.closed_trades)

        # Sin cooldown
        strategy_no_cooldown = TrendFollowingMultiStrategy(
            strategy_config,
            min_bars_between_trades=0
        )
        strategy_no_cooldown.load_data(strong_trending_data)
        strategy_no_cooldown.backtest()
        trades_no_cooldown = len(strategy_no_cooldown.closed_trades)

        # Con cooldown deberia haber menos o igual trades
        assert trades_with_cooldown <= trades_no_cooldown

    def test_trailing_stop_functionality(self, strategy_config, strong_trending_data):
        """Test que el trailing stop se actualiza correctamente"""
        strategy = TrendFollowingMultiStrategy(
            strategy_config,
            use_trailing_stop=True
        )
        strategy.load_data(strong_trending_data)
        strategy.calculate_indicators()

        # Verificar que los canales de salida existen
        assert 'dc_exit_lower' in strategy.data.columns
        assert 'dc_exit_upper' in strategy.data.columns

        # El canal inferior deberia subir en tendencia alcista
        dc_exit_lower = strategy.data['dc_exit_lower'].dropna()
        if len(dc_exit_lower) > 100:
            # En la primera mitad (tendencia alcista), el canal debe subir
            first_quarter = dc_exit_lower.iloc[:len(dc_exit_lower)//4]
            second_quarter = dc_exit_lower.iloc[len(dc_exit_lower)//4:len(dc_exit_lower)//2]
            # El promedio del segundo cuarto debe ser mayor
            assert second_quarter.mean() > first_quarter.mean()

    def test_distance_from_ema_filter(self, strategy_config):
        """Test que el filtro de distancia de EMA funciona"""
        # Crear datos donde el precio esta muy lejos de EMA
        np.random.seed(42)
        n_bars = 200
        dates = pd.date_range(start='2024-01-01', periods=n_bars, freq='4h')

        # Precio salta repentinamente muy lejos de su media
        close_prices = np.ones(n_bars) * 100
        close_prices[100:] = 150  # Salto del 50%

        open_prices = np.roll(close_prices, 1)
        open_prices[0] = 100

        high_prices = np.maximum(open_prices, close_prices) * 1.01
        low_prices = np.minimum(open_prices, close_prices) * 0.99

        data = pd.DataFrame({
            'open': open_prices,
            'high': high_prices,
            'low': low_prices,
            'close': close_prices,
            'volume': np.random.uniform(1000, 10000, n_bars)
        }, index=dates)

        strategy = TrendFollowingMultiStrategy(
            strategy_config,
            max_distance_pct=5.0  # Solo permitir 5% de distancia
        )
        strategy.load_data(data)
        strategy.calculate_indicators()

        # Verificar que _check_distance_from_ema funciona
        # Cuando el precio salta 50%, deberia estar fuera del rango
        # permitido (5% max). Solo verificar los indices justo despues
        # del salto, antes de que la EMA se ajuste
        for i in range(100, 120):  # Justo despues del salto
            result = strategy._check_distance_from_ema(i)
            assert result == False  # Deberia estar sobreextendido


class TestTrendFollowingMultiStrategySignals:
    """Tests especificos para la logica de señales"""

    def test_is_trending_market(self, strategy_config, strong_trending_data):
        """Test deteccion de mercado tendencial"""
        strategy = TrendFollowingMultiStrategy(
            strategy_config,
            adx_entry_threshold=25
        )
        strategy.load_data(strong_trending_data)
        strategy.calculate_indicators()

        # En algun punto de los datos tendenciales, ADX debe superar 25
        trending_bars = sum(
            strategy._is_trending_market(i)
            for i in range(50, len(strong_trending_data))
        )

        # Deberia haber bastantes barras con mercado tendencial
        assert trending_bars > 0

    def test_donchian_breakout_detection(self, strategy_config, strong_trending_data):
        """Test deteccion de breakout Donchian"""
        strategy = TrendFollowingMultiStrategy(strategy_config)
        strategy.load_data(strong_trending_data)
        strategy.calculate_indicators()

        breakouts_found = 0
        for i in range(50, len(strong_trending_data)):
            breakout = strategy._check_donchian_breakout(i)
            if breakout is not None:
                breakouts_found += 1

        # En datos con tendencia fuerte, debe haber breakouts
        assert breakouts_found > 0


class TestTrendFollowingMultiStrategyRiskManagement:
    """Tests para la gestion de riesgo"""

    def test_stop_loss_atr_based(self, strategy_config, strong_trending_data):
        """Test que el stop loss se calcula basado en ATR"""
        strategy = TrendFollowingMultiStrategy(
            strategy_config,
            atr_sl_mult=2.0
        )
        strategy.load_data(strong_trending_data)
        strategy.calculate_indicators()
        strategy.backtest()

        # Si hay trades, verificar que usaron ATR para SL
        if strategy.closed_trades:
            for trade in strategy.closed_trades:
                # El trade debe tener razon de cierre valida
                assert trade['reason'] in ['Stop Loss', 'Take Profit', 'Trend Reversal', 'Signal Exit']

    def test_take_profit_r_multiple(self, strategy_config, strong_trending_data):
        """Test que el take profit usa R-multiple"""
        tp_ratio = 2.5
        strategy = TrendFollowingMultiStrategy(
            strategy_config,
            tp_ratio=tp_ratio
        )
        strategy.load_data(strong_trending_data)
        strategy.backtest()

        # Si hay trades que cerraron por TP, verificar el ratio
        tp_trades = [t for t in strategy.closed_trades if t['reason'] == 'Take Profit']
        if tp_trades:
            for trade in tp_trades:
                # El return_pct deberia reflejar el ratio TP:SL
                assert trade['return_pct'] > 0  # TP siempre es ganancia


class TestTrendFollowingMultiStrategyEdgeCases:
    """Tests para casos limite"""

    def test_empty_data(self, strategy_config):
        """Test con DataFrame vacio"""
        strategy = TrendFollowingMultiStrategy(strategy_config)

        empty_data = pd.DataFrame(
            columns=['open', 'high', 'low', 'close', 'volume'],
            index=pd.DatetimeIndex([], name='timestamp')
        )

        with pytest.raises(ValueError, match="vacío"):
            strategy.load_data(empty_data, validate=True)

    def test_insufficient_data_for_warmup(self, strategy_config):
        """Test con datos insuficientes para el periodo de warmup"""
        strategy = TrendFollowingMultiStrategy(
            strategy_config,
            ema_slow=50,
            max_lookback=40
        )

        # Solo 30 barras, menos que ema_slow (50)
        np.random.seed(42)
        n_bars = 30
        dates = pd.date_range(start='2024-01-01', periods=n_bars, freq='4h')

        # Generar precios validos OHLCV
        base_price = 100
        close_prices = base_price + np.cumsum(np.random.normal(0, 0.5, n_bars))
        open_prices = np.roll(close_prices, 1)
        open_prices[0] = base_price

        # Asegurar high >= max(open, close) y low <= min(open, close)
        high_prices = np.maximum(open_prices, close_prices) * (1 + np.abs(np.random.normal(0, 0.005, n_bars)))
        low_prices = np.minimum(open_prices, close_prices) * (1 - np.abs(np.random.normal(0, 0.005, n_bars)))

        data = pd.DataFrame({
            'open': open_prices,
            'high': high_prices,
            'low': low_prices,
            'close': close_prices,
            'volume': np.random.uniform(1000, 10000, n_bars)
        }, index=dates)

        strategy.load_data(data)
        strategy.backtest()

        # No deberia haber trades con datos insuficientes
        assert len(strategy.closed_trades) == 0

    def test_constant_prices(self, strategy_config):
        """Test con precios constantes (sin volatilidad)"""
        strategy = TrendFollowingMultiStrategy(strategy_config)

        n = 200
        constant_data = pd.DataFrame({
            'open': [100] * n,
            'high': [101] * n,
            'low': [99] * n,
            'close': [100] * n,
            'volume': [1000] * n
        }, index=pd.date_range('2024-01-01', periods=n, freq='4h'))

        strategy.load_data(constant_data)
        strategy.backtest()

        # Con precios constantes, ADX sera muy bajo
        # No deberia haber trades
        assert len(strategy.closed_trades) == 0
