"""
Clases base para el sistema de trading.
Contiene dataclasses y la clase abstracta TradingStrategy.
"""

import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from abc import ABC, abstractmethod
import logging

logger = logging.getLogger(__name__)


@dataclass
class TradeSignal:
    """Estructura para señales de trading"""
    timestamp: datetime
    signal: str  # 'BUY', 'SELL', 'HOLD'
    price: float
    confidence: float  # 0 a 1
    indicators: Dict[str, float]


@dataclass
class Position:
    """Estructura para posiciones abiertas"""
    entry_time: datetime
    entry_price: float
    quantity: float
    position_type: str  # 'LONG' o 'SHORT'
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    entry_equity: Optional[float] = None
    entry_bar_index: Optional[int] = None


@dataclass
class StrategyConfig:
    """Configuración de la estrategia"""
    symbol: str
    timeframe: str
    initial_capital: float
    risk_per_trade: float  # Porcentaje del capital
    max_positions: int
    maker_fee: float = 0.1  # Fee para órdenes limit (%)
    taker_fee: float = 0.1  # Fee para órdenes market (%)
    slippage: float = 0.05  # Slippage estimado en porcentaje

    @property
    def commission(self) -> float:
        """Backward compatibility: retorna taker_fee como default"""
        return self.taker_fee

    def get_fee(self, is_maker: bool = False) -> float:
        """Retorna el fee según tipo de orden"""
        return self.maker_fee if is_maker else self.taker_fee


def validate_ohlcv_data(df: pd.DataFrame, strict: bool = True) -> Tuple[bool, List[str]]:
    """
    Valida la integridad de datos OHLCV.

    Args:
        df: DataFrame con datos OHLCV
        strict: Si True, cualquier error hace fallar la validación

    Returns:
        Tuple[bool, List[str]]: (es_válido, lista_de_errores)
    """
    errors = []

    # Verificar columnas requeridas
    required_columns = ['open', 'high', 'low', 'close', 'volume']
    missing = [c for c in required_columns if c not in df.columns]
    if missing:
        errors.append(f"Columnas faltantes: {missing}")
        return False, errors  # No podemos continuar sin columnas

    # Verificar DataFrame vacío
    if len(df) == 0:
        errors.append("DataFrame vacío")
        return False, errors

    # Verificar integridad OHLC
    invalid_high_low = (df['high'] < df['low']).sum()
    if invalid_high_low > 0:
        errors.append(f"Datos inválidos: high < low en {invalid_high_low} filas")

    invalid_high = ((df['high'] < df['open']) | (df['high'] < df['close'])).sum()
    if invalid_high > 0:
        errors.append(f"Datos inválidos: high no es el máximo en {invalid_high} filas")

    invalid_low = ((df['low'] > df['open']) | (df['low'] > df['close'])).sum()
    if invalid_low > 0:
        errors.append(f"Datos inválidos: low no es el mínimo en {invalid_low} filas")

    # Verificar valores no positivos en precios
    for col in ['open', 'high', 'low', 'close']:
        non_positive = (df[col] <= 0).sum()
        if non_positive > 0:
            errors.append(f"Valores no positivos en '{col}': {non_positive} filas")

    # Verificar volumen negativo
    negative_volume = (df['volume'] < 0).sum()
    if negative_volume > 0:
        errors.append(f"Volumen negativo en {negative_volume} filas")

    # Verificar NaN
    nan_counts = df[required_columns].isna().sum()
    nan_cols = nan_counts[nan_counts > 0]
    if len(nan_cols) > 0:
        errors.append(f"Valores NaN encontrados: {nan_cols.to_dict()}")

    # Verificar Inf
    numeric_cols = df[required_columns].select_dtypes(include=[np.number])
    inf_counts = np.isinf(numeric_cols).sum()
    inf_cols = inf_counts[inf_counts > 0]
    if len(inf_cols) > 0:
        errors.append(f"Valores Inf encontrados: {inf_cols.to_dict()}")

    is_valid = len(errors) == 0 if strict else not any("Columnas faltantes" in e or "DataFrame vacío" in e for e in errors)

    return is_valid, errors


def sanitize_ohlcv_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Limpia datos OHLCV removiendo filas problemáticas.

    Args:
        df: DataFrame con datos OHLCV

    Returns:
        DataFrame limpio
    """
    df = df.copy()
    required_columns = ['open', 'high', 'low', 'close', 'volume']

    # Remover filas con NaN en columnas requeridas
    initial_len = len(df)
    df = df.dropna(subset=required_columns)

    # Remover filas con valores no positivos en precios
    for col in ['open', 'high', 'low', 'close']:
        df = df[df[col] > 0]

    # Remover filas con volumen negativo
    df = df[df['volume'] >= 0]

    # Remover filas con Inf
    numeric_cols = df[required_columns].select_dtypes(include=[np.number]).columns
    df = df[~np.isinf(df[numeric_cols]).any(axis=1)]

    # Corregir integridad OHLC: ajustar high/low si están mal
    df['high'] = df[['open', 'high', 'low', 'close']].max(axis=1)
    df['low'] = df[['open', 'high', 'low', 'close']].min(axis=1)

    removed = initial_len - len(df)
    if removed > 0:
        logger.warning(f"sanitize_ohlcv_data: removidas {removed} filas problemáticas")

    return df


class TradingStrategy(ABC):
    """
    Clase base abstracta para todas las estrategias de trading.

    Soporta dependency injection opcional para:
    - data_validator: Validador de datos OHLCV
    - position_sizer: Calculador de tamaño de posición

    Ejemplo con DI:
        from strategytrader.interfaces import DefaultDataValidator, FixedFractionalSizer

        strategy = MyStrategy(
            config,
            data_validator=DefaultDataValidator(strict=False),
            position_sizer=FixedFractionalSizer(risk_pct=1.5)
        )
    """

    def __init__(
        self,
        config: StrategyConfig,
        data_validator: Optional[object] = None,
        position_sizer: Optional[object] = None
    ):
        """
        Args:
            config: Configuración de la estrategia
            data_validator: Validador de datos opcional (debe tener métodos validate/sanitize)
            position_sizer: Position sizer opcional (debe tener método calculate_size)
        """
        self.config = config
        self.data: Optional[pd.DataFrame] = None
        self.positions: List[Position] = []
        self.closed_trades: List[Dict] = []
        self.capital = config.initial_capital
        self.equity_curve: List[float] = [config.initial_capital]
        self.warmup_bars: int = 0  # Barras de warmup a excluir del cálculo Buy & Hold

        # Dependency injection (opcional)
        self._data_validator = data_validator
        self._position_sizer = position_sizer

    def load_data(self, data: pd.DataFrame, validate: bool = True, auto_sanitize: bool = False):
        """
        Carga y valida los datos de mercado.

        Args:
            data: DataFrame con datos OHLCV
            validate: Si True, valida la integridad de los datos
            auto_sanitize: Si True, limpia automáticamente datos problemáticos

        Raises:
            ValueError: Si los datos no pasan la validación
        """
        if validate:
            # Usar validador inyectado si existe
            if self._data_validator is not None and hasattr(self._data_validator, 'validate'):
                result = self._data_validator.validate(data)
                if hasattr(result, 'is_valid'):
                    if not result.is_valid:
                        errors_str = '; '.join(result.errors) if hasattr(result, 'errors') else str(result)
                        raise ValueError(f"Datos OHLCV inválidos: {errors_str}")
                    elif hasattr(result, 'warnings') and result.warnings:
                        logger.warning(f"Advertencias en datos OHLCV: {'; '.join(result.warnings)}")
            else:
                # Fallback a validación por defecto
                is_valid, errors = validate_ohlcv_data(data, strict=not auto_sanitize)
                if not is_valid:
                    raise ValueError(f"Datos OHLCV inválidos: {'; '.join(errors)}")
                elif errors:
                    logger.warning(f"Advertencias en datos OHLCV: {'; '.join(errors)}")

        if auto_sanitize:
            # Usar sanitizer inyectado si existe
            if self._data_validator is not None and hasattr(self._data_validator, 'sanitize'):
                data = self._data_validator.sanitize(data)
            else:
                data = sanitize_ohlcv_data(data)

        self.data = data.copy()

        # Validar y configurar el índice como DatetimeIndex
        if isinstance(self.data.index, pd.DatetimeIndex):
            # Ya es DatetimeIndex, verificar que no tenga fechas de 1970 (señal de índice incorrecto)
            if len(self.data) > 0:
                first_timestamp = pd.Timestamp(self.data.index[0])
                if first_timestamp.year < 2000:
                    logger.warning(
                        f"DataFrame tiene índice DatetimeIndex pero con fechas sospechosas ({first_timestamp}). "
                        "Verificar que los datos OHLCV tienen timestamps correctos."
                    )
        elif 'timestamp' in self.data.columns:
            # Si hay columna timestamp, usarla como índice
            logger.debug("Estableciendo columna 'timestamp' como índice del DataFrame")
            self.data['timestamp'] = pd.to_datetime(self.data['timestamp'])
            self.data = self.data.set_index('timestamp')
        elif isinstance(self.data.index, pd.RangeIndex):
            # RangeIndex numérico - esto causará fechas de 1970
            raise ValueError(
                "El DataFrame tiene índice numérico (RangeIndex) sin columna 'timestamp'. "
                "Los datos OHLCV deben tener timestamps válidos como índice o columna 'timestamp'. "
                "Verifica que los datos se obtuvieron correctamente del exchange."
            )
        else:
            # Intentar convertir, pero con validación
            try:
                self.data.index = pd.to_datetime(self.data.index)
                # Verificar resultado
                if len(self.data) > 0:
                    first_timestamp = pd.Timestamp(self.data.index[0])
                    if first_timestamp.year < 2000:
                        raise ValueError(
                            f"La conversión del índice produjo fechas inválidas ({first_timestamp}). "
                            "Verifica que los datos OHLCV tienen timestamps correctos."
                        )
            except ValueError:
                raise  # Re-lanzar ValueError de la validación de fecha
            except Exception as e:
                raise ValueError(
                    f"No se pudo convertir el índice del DataFrame a datetime: {e}. "
                    "Los datos OHLCV deben tener timestamps válidos."
                )

    @abstractmethod
    def calculate_indicators(self):
        """Calcula todos los indicadores técnicos necesarios"""
        pass

    @abstractmethod
    def generate_signals(self) -> pd.Series:
        """Genera señales de compra/venta basadas en los indicadores"""
        pass

    def _calculate_equity(self, current_price: float) -> float:
        """
        Calcula el equity total actual (capital + valor de posiciones abiertas).

        Args:
            current_price: Precio actual del activo

        Returns:
            Equity total
        """
        total = self.capital
        for pos in self.positions:
            if pos.position_type == 'LONG':
                total += pos.quantity * current_price
            else:  # SHORT
                total += pos.quantity * (2 * pos.entry_price - current_price)
        return total

    def calculate_position_size(self, price: float, stop_loss: float, volatility: Optional[float] = None) -> float:
        """
        Calcula el tamaño de posición basado en riesgo.

        Args:
            price: Precio de entrada
            stop_loss: Precio de stop loss
            volatility: Volatilidad opcional (ATR) para position sizers basados en vol

        Returns:
            Tamaño de posición (0 si los parámetros son inválidos)
        """
        # Usar position sizer inyectado si existe
        if self._position_sizer is not None and hasattr(self._position_sizer, 'calculate_size'):
            try:
                return self._position_sizer.calculate_size(
                    capital=self.capital,
                    price=price,
                    stop_loss=stop_loss,
                    volatility=volatility
                )
            except Exception as e:
                logger.warning(f"calculate_position_size: error en position_sizer inyectado: {e}")
                # Fallback a cálculo por defecto

        # Cálculo por defecto
        # Validaciones de entrada
        if price <= 0:
            logger.warning(f"calculate_position_size: price inválido ({price})")
            return 0

        if stop_loss < 0:
            logger.warning(f"calculate_position_size: stop_loss inválido ({stop_loss})")
            return 0

        if self.capital <= 0:
            logger.warning(f"calculate_position_size: capital insuficiente ({self.capital})")
            return 0

        risk_amount = self.capital * (self.config.risk_per_trade / 100)
        risk_per_unit = abs(price - stop_loss)

        # Protección contra división por cero o riesgo muy pequeño
        MIN_RISK_PER_UNIT = 1e-10
        if risk_per_unit < MIN_RISK_PER_UNIT:
            logger.warning(f"calculate_position_size: risk_per_unit muy pequeño ({risk_per_unit})")
            return 0

        position_size = risk_amount / risk_per_unit

        # Verificar overflow
        if not np.isfinite(position_size):
            logger.warning(f"calculate_position_size: overflow en cálculo de posición")
            return 0

        max_position_value = self.capital * 0.95
        position_size = min(position_size, max_position_value / price)

        return position_size

    def open_position(
        self,
        signal: TradeSignal,
        stop_loss: float,
        take_profit: float,
        bar_index: int = 0,
        current_price: Optional[float] = None
    ):
        """Abre una nueva posición"""
        if len(self.positions) >= self.config.max_positions:
            return

        position_size = self.calculate_position_size(signal.price, stop_loss)

        if position_size > 0:
            # Calcular entry_equity antes de abrir la posición
            price_for_equity = current_price if current_price is not None else signal.price
            entry_equity = self._calculate_equity(price_for_equity)

            position = Position(
                entry_time=signal.timestamp,
                entry_price=signal.price,
                quantity=position_size,
                position_type=signal.signal,
                stop_loss=stop_loss,
                take_profit=take_profit,
                entry_equity=entry_equity,
                entry_bar_index=bar_index
            )
            self.positions.append(position)

            # Entry siempre usa taker fee (orden market)
            entry_fee = self.config.get_fee(is_maker=False)
            cost = position_size * signal.price * (1 + entry_fee / 100)
            self.capital -= cost

    def close_position(
        self,
        position: Position,
        exit_price: float,
        exit_time: datetime,
        reason: str,
        bar_index: int = 0,
        current_price: Optional[float] = None,
        # Parámetros para trades parciales
        is_partial: bool = False,
        parent_trade_id: Optional[int] = None,
        partial_sequence: int = 1,
        group_id: Optional[str] = None,
        # P&L acumulado previo del grupo (para trades parciales)
        prior_group_pnl: float = 0.0,
    ):
        """Cierra una posición existente"""
        if position.position_type == 'LONG':
            pnl = (exit_price - position.entry_price) * position.quantity
        else:
            pnl = (position.entry_price - exit_price) * position.quantity

        # Stop Loss y Take Profit son órdenes limit (maker), Signal Exit es market (taker)
        is_exit_maker = reason in ('Stop Loss', 'Take Profit')
        entry_fee = self.config.get_fee(is_maker=False)  # Entry siempre market
        exit_fee = self.config.get_fee(is_maker=is_exit_maker)

        # Comisión total: entry + exit
        entry_commission = position.entry_price * position.quantity * (entry_fee / 100)
        exit_commission = exit_price * position.quantity * (exit_fee / 100)
        commission = entry_commission + exit_commission
        net_pnl = pnl - commission

        # Calcular return_pct con protección contra división por cero
        position_value = position.entry_price * position.quantity
        if position_value > 0:
            return_pct = (net_pnl / position_value) * 100
        else:
            return_pct = 0.0
            logger.warning(f"close_position: position_value es cero o negativo ({position_value})")

        # Calcular exit_equity y bars_open
        # exit_equity = entry_equity + P&L acumulado del grupo (incluye trades parciales previos)
        entry_equity = position.entry_equity or self.config.initial_capital
        exit_equity = entry_equity + prior_group_pnl + net_pnl
        bars_open = bar_index - position.entry_bar_index if position.entry_bar_index is not None else 0

        # Calcular cumulative_pnl (suma de pnl de trades cerrados + este trade)
        cumulative_pnl = sum(t['pnl'] for t in self.closed_trades) + net_pnl

        self.closed_trades.append({
            'entry_time': position.entry_time,
            'exit_time': exit_time,
            'entry_price': position.entry_price,
            'exit_price': exit_price,
            'quantity': position.quantity,
            'position_type': position.position_type,
            'pnl': net_pnl,
            'return_pct': return_pct,
            'reason': reason,
            # Detalles de comisiones
            'commission_total': commission,
            'commission_entry': entry_commission,
            'commission_entry_type': 'taker',  # Entry siempre es market/taker
            'commission_exit': exit_commission,
            'commission_exit_type': 'maker' if is_exit_maker else 'taker',
            # Nuevos campos para exportación CSV
            'entry_equity': position.entry_equity,
            'exit_equity': exit_equity,
            'stop_loss_price': position.stop_loss,
            'take_profit_price': position.take_profit,
            'bars_open': bars_open,
            'cumulative_pnl': cumulative_pnl,
            # Campos para trades parciales (vinculación de grupo)
            'is_partial': is_partial,
            'parent_trade_id': parent_trade_id,
            'partial_sequence': partial_sequence,
            'group_id': group_id,
        })

        if position.position_type == 'LONG':
            # LONG: vendemos y recibimos el valor de venta
            self.capital += (position.quantity * exit_price * (1 - exit_fee / 100))
        else:
            # SHORT: recuperamos margen + P&L - fees
            # Al abrir restamos: entry * qty * (1 + entry_fee)
            # Al cerrar devolvemos: 2*entry*qty - exit*qty*(1 + exit_fee)
            # Net change = entry*qty - exit*qty - fees = P&L - fees (correcto)
            self.capital += position.quantity * (2 * position.entry_price - exit_price * (1 + exit_fee / 100))
        self.positions.remove(position)

    def backtest(self):
        """Ejecuta el backtest de la estrategia"""
        if self.data is None:
            raise ValueError("Primero debes cargar los datos con load_data()")

        self.calculate_indicators()
        signals = self.generate_signals()

        for i in range(self.warmup_bars, len(self.data)):
            current_bar = self.data.iloc[i]
            current_time = self.data.index[i]
            current_price = current_bar['close']

            for position in self.positions.copy():
                if position.stop_loss and current_price <= position.stop_loss:
                    self.close_position(
                        position, position.stop_loss, current_time, 'Stop Loss',
                        bar_index=i, current_price=current_price
                    )
                elif position.take_profit and current_price >= position.take_profit:
                    self.close_position(
                        position, position.take_profit, current_time, 'Take Profit',
                        bar_index=i, current_price=current_price
                    )

            if pd.notna(signals.iloc[i]):
                signal_type = signals.iloc[i]

                if signal_type == 'BUY' and len(self.positions) < self.config.max_positions:
                    signal = TradeSignal(
                        timestamp=current_time,
                        signal='LONG',
                        price=current_price,
                        confidence=1.0,
                        indicators={}
                    )
                    stop_loss = current_price * 0.98
                    take_profit = current_price * 1.04
                    self.open_position(
                        signal, stop_loss, take_profit,
                        bar_index=i, current_price=current_price
                    )

                elif signal_type == 'SELL' and len(self.positions) > 0:
                    for position in self.positions.copy():
                        self.close_position(
                            position, current_price, current_time, 'Signal Exit',
                            bar_index=i, current_price=current_price
                        )

            # Usar _calculate_equity para consistencia
            total_equity = self._calculate_equity(current_price)
            self.equity_curve.append(total_equity)

    def get_performance_metrics(self) -> Dict:
        """Calcula métricas de rendimiento"""
        if not self.closed_trades:
            # Retornar métricas en 0 en lugar de dict vacío para evitar -inf en optimizador
            return {
                'total_trades': 0,
                'total_individual_trades': 0,
                'winning_trades': 0,
                'losing_trades': 0,
                'win_rate_pct': 0.0,
                'profit_factor': 0.0,
                'total_return_pct': 0.0,
                'max_drawdown_pct': 0.0,
                'final_capital': self.config.initial_capital,
                'avg_win': 0.0,
                'avg_loss': 0.0,
                'risk_reward_ratio': 0.0,
                'sharpe_ratio': 0.0,
                'sortino_ratio': 0.0,
                'calmar_ratio': 0.0,
                'omega_ratio': 0.0,
                'recovery_factor': 0.0,
                'adjusted_profit_factor': 0.0,
                'expectancy_per_trade': 0.0,
                'omega_ratio_zero': 0.0,
                'mean_reversion_score': 0.0,
                'mean_reversion_optimization_target': 0.0,
                'mrqs': 0.0,
                'mrqs_raw': 0.0,
                'mrqs_trade_penalty': 0.0,
                'buy_hold_return_pct': 0.0,
                'strategy_vs_hold_pct': 0.0,
                # Advanced composite metrics
                'sqn': 0.0,
                'sqn_score': 'N/A',
                'ulcer_index': 0.0,
                'ulcer_performance_index': 0.0,
                'r_expectancy': 0.0,
                'r_multiple_mean': 0.0,
                'r_multiple_std': 0.0,
                'lake_ratio': 0.0,
                'gain_to_pain_ratio': 0.0,
                'weighted_composite_score': 0.0,
                # Trend following metrics
                'tfqs': 0.0,
                'tfqs_raw': 0.0,
                'tfqs_trade_penalty': 0.0,
                'trend_following_optimization_target': 0.0,
                'avg_r_multiple': 0.0,
                # MRTC metrics (trailing callback strategies)
                'mrtc_optimizer': 0.0,
                'mrtc_raw': 0.0,
                'mrtc_partial_tp_rate': 0.0,
                'mrtc_trailing_efficiency': 0.0,
                'mrtc_trade_penalty': 0.0,
            }

        trades_df = pd.DataFrame(self.closed_trades)

        # Total de trades individuales (antes de consolidar grupos)
        total_individual_trades = len(trades_df)

        # ================================================================
        # CONSOLIDAR TRADES POR GRUPO (para trades parciales)
        # Trades con el mismo group_id se consideran una sola posición
        # ================================================================
        if 'group_id' in trades_df.columns:
            # Separar trades con y sin grupo
            grouped_trades = trades_df[trades_df['group_id'].notna()]
            ungrouped_trades = trades_df[trades_df['group_id'].isna()]

            # Consolidar P&L por grupo
            consolidated_pnls = []

            # Trades sin grupo: cada uno es una posición
            for _, trade in ungrouped_trades.iterrows():
                consolidated_pnls.append(trade['pnl'])

            # Trades con grupo: sumar P&L del grupo
            if len(grouped_trades) > 0:
                group_pnls = grouped_trades.groupby('group_id')['pnl'].sum()
                consolidated_pnls.extend(group_pnls.tolist())

            # Calcular métricas basadas en posiciones consolidadas
            total_positions = len(consolidated_pnls)
            winning_positions = sum(1 for pnl in consolidated_pnls if pnl > 0)
            losing_positions = sum(1 for pnl in consolidated_pnls if pnl < 0)

            # Para avg_win/avg_loss, usar P&L consolidado de posiciones
            winning_pnls = [pnl for pnl in consolidated_pnls if pnl > 0]
            losing_pnls = [pnl for pnl in consolidated_pnls if pnl < 0]

            total_trades = total_positions  # Win rate basado en posiciones
            winning_trades = winning_positions
            losing_trades = losing_positions
            avg_win = sum(winning_pnls) / len(winning_pnls) if winning_pnls else 0
            avg_loss = sum(losing_pnls) / len(losing_pnls) if losing_pnls else 0
        else:
            # Sin grupos, comportamiento original
            total_trades = len(trades_df)
            winning_trades = len(trades_df[trades_df['pnl'] > 0])
            losing_trades = len(trades_df[trades_df['pnl'] < 0])
            avg_win = trades_df[trades_df['pnl'] > 0]['pnl'].mean() if winning_trades > 0 else 0
            avg_loss = trades_df[trades_df['pnl'] < 0]['pnl'].mean() if losing_trades > 0 else 0

        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0

        # Risk/Reward Ratio
        rr_ratio = abs(avg_win / avg_loss) if avg_loss != 0 else (10.0 if avg_win > 0 else 0.0)

        # Profit factor con protección completa contra división por cero
        if losing_trades > 0 and avg_loss != 0:
            total_loss = abs(avg_loss * losing_trades)
            if total_loss > 0:
                profit_factor = abs(avg_win * winning_trades) / total_loss
            else:
                profit_factor = float('inf') if winning_trades > 0 else 0.0
        else:
            profit_factor = float('inf') if winning_trades > 0 else 0.0

        # Total return con protección contra initial_capital = 0
        if self.config.initial_capital > 0:
            total_return = ((self.equity_curve[-1] - self.config.initial_capital) / self.config.initial_capital) * 100
        else:
            total_return = 0.0
            logger.warning("get_performance_metrics: initial_capital es cero")

        # Buy & Hold return (benchmark) - comparar primer vs último precio
        # Excluir barras de warmup para calcular sobre el rango real del usuario
        buy_hold_return = 0.0
        if self.data is not None and len(self.data) > self.warmup_bars and 'close' in self.data.columns:
            start_idx = self.warmup_bars
            first_price = float(self.data['close'].iloc[start_idx])
            last_price = float(self.data['close'].iloc[-1])
            if first_price > 0:
                buy_hold_return = ((last_price - first_price) / first_price) * 100

        # Alpha vs Buy & Hold (strategy outperformance)
        strategy_vs_hold = total_return - buy_hold_return

        equity_series = pd.Series(self.equity_curve)
        rolling_max = equity_series.expanding().max()

        # Drawdown con protección contra rolling_max = 0
        with np.errstate(divide='ignore', invalid='ignore'):
            drawdown = np.where(
                rolling_max > 0,
                (equity_series - rolling_max) / rolling_max * 100,
                0.0
            )
        max_drawdown = np.nanmin(drawdown) if len(drawdown) > 0 else 0.0

        returns = equity_series.pct_change().dropna()
        std_returns = returns.std()

        # Calcular períodos por año según timeframe (crypto 24/7, stocks 252 días)
        # Mapeo de timeframe a períodos por año
        timeframe = self.config.timeframe.lower() if hasattr(self.config, 'timeframe') else '1d'
        periods_per_year_map = {
            '1m': 525600,   # 60 * 24 * 365
            '3m': 175200,   # 20 * 24 * 365
            '5m': 105120,   # 12 * 24 * 365
            '15m': 35040,   # 4 * 24 * 365
            '30m': 17520,   # 2 * 24 * 365
            '1h': 8760,     # 24 * 365
            '2h': 4380,     # 12 * 365
            '4h': 2190,     # 6 * 365
            '6h': 1460,     # 4 * 365
            '8h': 1095,     # 3 * 365
            '12h': 730,     # 2 * 365
            '1d': 365,
            '3d': 122,
            '1w': 52,
        }
        periods_per_year = periods_per_year_map.get(timeframe, 365)
        annualization_factor = np.sqrt(periods_per_year)

        if len(returns) > 0 and std_returns > 0 and np.isfinite(std_returns):
            sharpe_ratio = (returns.mean() / std_returns) * annualization_factor
        else:
            sharpe_ratio = 0.0

        # Sortino Ratio (solo downside risk)
        downside_returns = returns[returns < 0]
        downside_std = downside_returns.std() if len(downside_returns) > 0 else 0.0
        if len(returns) > 0 and downside_std > 0 and np.isfinite(downside_std):
            sortino_ratio = (returns.mean() / downside_std) * annualization_factor
        else:
            sortino_ratio = 0.0

        # Calmar Ratio (CAGR / Max Drawdown)
        days = len(equity_series)
        years = days / 252 if days > 0 else 0
        if years > 0 and abs(max_drawdown) > 0:
            cagr = (((equity_series.iloc[-1] / self.config.initial_capital) ** (1 / years)) - 1) * 100
            calmar_ratio = cagr / abs(max_drawdown)
        else:
            calmar_ratio = 0.0

        # Omega Ratio (ganancias sobre threshold vs pérdidas)
        threshold = 0.0
        gains = returns[returns > threshold] - threshold
        losses = threshold - returns[returns < threshold]
        omega_ratio = gains.sum() / losses.sum() if losses.sum() > 0 else 0.0

        # Recovery Factor (ganancia neta / max drawdown)
        net_profit = equity_series.iloc[-1] - self.config.initial_capital
        max_dd_value = abs(max_drawdown) * self.config.initial_capital / 100
        recovery_factor = net_profit / max_dd_value if max_dd_value > 0 else 0.0

        # Mean Reversion metrics usando retornos de trades
        trade_returns = trades_df['return_pct'].values if 'return_pct' in trades_df.columns else np.array([])

        # Adjusted Profit Factor
        if total_trades >= 10 and profit_factor != float('inf'):
            adjusted_profit_factor = profit_factor * (1 - 1/np.sqrt(total_trades))
        else:
            adjusted_profit_factor = 0.0

        # Expectancy per Trade
        win_rate_decimal = win_rate / 100
        expectancy_per_trade = (win_rate_decimal * avg_win) - ((1 - win_rate_decimal) * abs(avg_loss))

        # Omega Ratio Zero (threshold=0, usando trade returns)
        if len(trade_returns) > 0:
            omega_gains = float(np.sum(trade_returns[trade_returns > 0]))
            omega_losses = float(np.abs(np.sum(trade_returns[trade_returns <= 0])))
            omega_ratio_zero = omega_gains / omega_losses if omega_losses > 0 else 10.0
        else:
            omega_ratio_zero = 0.0

        # Mean Reversion Score
        win_rate_component = 0.5 * min(win_rate_decimal / 0.65, 1.0)
        pf_for_score = profit_factor if profit_factor != float('inf') else 10.0
        pf_component = 0.5 * min(max(pf_for_score - 1.0, 0) / 0.8, 1.0) if pf_for_score < 100 else 0.5
        consistency_score = win_rate_component + pf_component
        dd_risk_component = 0.5 * max(1.0 - abs(max_drawdown) / 30.0, 0.0)
        recovery_component = 0.5 * min(max(recovery_factor, 0) / 2.0, 1.0)
        mean_reversion_score = 0.5 * consistency_score + 0.5 * (dd_risk_component + recovery_component) / 2

        # Mean Reversion Optimization Target
        max_allowed_dd = 25.0
        if abs(max_drawdown) > max_allowed_dd or total_trades < 10:
            mean_reversion_optimization_target = 0.0
        else:
            omega_comp = min(omega_ratio_zero / 2.0, 1.0)
            recovery_comp = min(max(recovery_factor, 0) / 3.0, 1.0)
            expectancy_comp = min(max(expectancy_per_trade, 0) / 2.0, 1.0)
            dd_comp = max(1.0 - abs(max_drawdown) / max_allowed_dd, 0.0)
            mean_reversion_optimization_target = 0.30 * omega_comp + 0.25 * recovery_comp + 0.25 * expectancy_comp + 0.20 * dd_comp

        # MRQS (Mean Reversion Quality Score) - optimizado para crypto futuros
        # Componentes ponderados
        sortino_score = min(sortino_ratio / 2.0, 1.5) if np.isfinite(sortino_ratio) else 0.0
        calmar_for_mrqs = (total_return / abs(max_drawdown)) if abs(max_drawdown) > 0 else 0.0
        calmar_score = min(calmar_for_mrqs / 1.5, 1.5)

        # Win rate ajustado (penaliza WR muy alto que indica overfitting)
        if win_rate_decimal < 0.35:
            wr_score = win_rate_decimal * 2
        elif win_rate_decimal > 0.85:
            wr_score = 1.7 - win_rate_decimal
        else:
            wr_score = 0.7 + (win_rate_decimal - 0.35)

        pf_for_mrqs = profit_factor if profit_factor != float('inf') and profit_factor < 10 else 10.0
        pf_score = min(pf_for_mrqs / 2.0, 1.0)

        # Expectancy score
        exp_score = min(max(expectancy_per_trade / 2.0, -0.5), 1.0)

        # Trade penalty (mínimo 30 trades para 4H)
        if total_trades < 15:
            mrqs_trade_penalty = 0.3
        elif total_trades < 30:
            mrqs_trade_penalty = 0.6 + (total_trades - 15) * 0.027
        else:
            mrqs_trade_penalty = 1.0

        mrqs_raw = (
            sortino_score * 0.40 +
            calmar_score * 0.25 +
            wr_score * 0.15 +
            pf_score * 0.10 +
            exp_score * 0.10
        )
        mrqs = mrqs_raw * mrqs_trade_penalty
        if not np.isfinite(mrqs):
            mrqs = 0.0

        # ================================================================
        # METRICAS COMPUESTAS AVANZADAS
        # ================================================================

        # 1. System Quality Number (SQN) - Van Tharp
        sqn = 0.0
        sqn_score = 'N/A'
        r_expectancy = 0.0
        r_multiple_mean = 0.0
        r_multiple_std = 0.0

        if total_trades >= 5:
            pnl_values = trades_df['pnl'].values.astype(float)
            losers_pnl = pnl_values[pnl_values < 0]

            if len(losers_pnl) > 0:
                r_value = abs(np.mean(losers_pnl))
            else:
                r_value = self.config.initial_capital * 0.01

            if r_value > 0:
                r_multiples = pnl_values / r_value
                r_multiples = r_multiples[~np.isnan(r_multiples) & ~np.isinf(r_multiples)]

                if len(r_multiples) >= 5:
                    r_multiple_mean = float(np.mean(r_multiples))
                    r_multiple_std = float(np.std(r_multiples))
                    r_expectancy = r_multiple_mean

                    if r_multiple_std > 0:
                        sqn = float(np.sqrt(len(r_multiples)) * (r_multiple_mean / r_multiple_std))

                        if sqn < 1.6:
                            sqn_score = 'Poor'
                        elif sqn < 2.0:
                            sqn_score = 'Below Average'
                        elif sqn < 2.5:
                            sqn_score = 'Average'
                        elif sqn < 3.0:
                            sqn_score = 'Good'
                        elif sqn < 5.0:
                            sqn_score = 'Excellent'
                        elif sqn < 7.0:
                            sqn_score = 'Superb'
                        else:
                            sqn_score = 'Holy Grail'

        # 2. Ulcer Index & UPI (Martin Ratio)
        ulcer_index = 0.0
        ulcer_performance_index = 0.0

        if len(equity_series) > 1:
            drawdown_pct_series = ((equity_series - rolling_max) / rolling_max * 100).fillna(0)
            squared_dd = drawdown_pct_series ** 2
            ulcer_index = float(np.sqrt(squared_dd.mean()))

            if ulcer_index > 0:
                periods = len(equity_series)
                rf_adjusted = (0.02 / 252) * periods * 100  # 2% annual risk-free
                excess_return = total_return - rf_adjusted
                ulcer_performance_index = float(excess_return / ulcer_index)

        # 3. Lake Ratio
        lake_ratio = 0.0
        if len(equity_series) > 1:
            dd_for_lake = ((rolling_max - equity_series) / rolling_max * 100).fillna(0)
            underwater_area = float(dd_for_lake.sum())
            if abs(total_return) > 0:
                lake_ratio = float(underwater_area / (abs(total_return) * len(equity_series)))

        # 4. Gain to Pain Ratio
        gain_to_pain_ratio = 0.0
        if len(returns) > 0:
            gains_sum = returns[returns > 0].sum()
            pains_sum = abs(returns[returns < 0].sum())
            if pains_sum > 0:
                gain_to_pain_ratio = float(gains_sum / pains_sum)
            elif gains_sum > 0:
                gain_to_pain_ratio = 10.0

        # 5. Weighted Composite Score
        def normalize_val(value, min_v, max_v):
            if value is None or not np.isfinite(value):
                return 0.0
            normalized = (value - min_v) / (max_v - min_v) if max_v > min_v else 0.0
            return max(0.0, min(1.0, normalized))

        sqn_norm = normalize_val(sqn, 0, 5)
        upi_norm = normalize_val(ulcer_performance_index, -2, 3)
        sortino_norm = normalize_val(sortino_ratio, -1, 3)
        pf_for_composite = profit_factor if profit_factor != float('inf') else 3.0
        pf_norm = normalize_val(pf_for_composite, 0, 3)
        rf_norm = normalize_val(recovery_factor, 0, 5)

        wr_decimal = win_rate / 100
        if wr_decimal < 0.30:
            wr_norm = wr_decimal / 0.30 * 0.5
        elif wr_decimal > 0.85:
            wr_norm = max(0.2, 0.5 - (wr_decimal - 0.85) / 0.15 * 0.3)
        elif wr_decimal > 0.75:
            wr_norm = 0.8 - (wr_decimal - 0.75) / 0.10 * 0.2
        else:
            wr_norm = 0.5 + (wr_decimal - 0.30) / 0.45 * 0.5
        wr_norm = max(0.0, min(1.0, wr_norm))

        if total_trades < 10:
            trade_mult = 0.3
        elif total_trades < 30:
            trade_mult = 0.5 + (total_trades - 10) * 0.025
        elif total_trades < 50:
            trade_mult = 0.75 + (total_trades - 30) * 0.0125
        else:
            trade_mult = 1.0

        raw_composite = (
            0.25 * sqn_norm +
            0.20 * upi_norm +
            0.20 * sortino_norm +
            0.15 * pf_norm +
            0.10 * wr_norm +
            0.10 * rf_norm
        )
        weighted_composite_score = float(raw_composite * trade_mult)

        # ================================================================
        # TREND FOLLOWING METRICS
        # ================================================================
        # avg_r_multiple ya calculado arriba (r_expectancy = avg R-multiple)
        avg_r_multiple = r_expectancy

        # SQN score para TF (normalizado diferente)
        sqn_score_tf = min(sqn / 3.5, 1.5) if sqn > 0 else 0.0

        # Calmar score para TF
        calmar_for_tf = (total_return / abs(max_drawdown)) if abs(max_drawdown) > 0 else 0.0
        calmar_score_tf = min(calmar_for_tf / 2.0, 1.5) if calmar_for_tf > 0 else 0.0

        # R-Expectancy score
        r_exp_score_tf = min(avg_r_multiple / 1.0, 1.5) if avg_r_multiple > 0 else 0.0

        # Risk/Reward score
        if rr_ratio >= 2.0:
            rr_score_tf = min((rr_ratio - 1.0) / 2.0, 1.0)
        elif rr_ratio >= 1.0:
            rr_score_tf = (rr_ratio - 1.0) / 2.0
        else:
            rr_score_tf = 0.0

        # Recovery Factor score
        rf_score_tf = min(max(recovery_factor, 0) / 3.0, 1.0)

        # Win rate penalty para TF (tolera bajo win rate)
        if wr_decimal < 0.20:
            wr_penalty_tf = 0.5
        elif wr_decimal > 0.70:
            wr_penalty_tf = 0.8
        else:
            wr_penalty_tf = 1.0

        # Trade penalty para TF (menos exigente)
        if total_trades < 5:
            tfqs_trade_penalty = 0.2
        elif total_trades < 10:
            tfqs_trade_penalty = 0.4 + (total_trades - 5) * 0.08
        elif total_trades < 20:
            tfqs_trade_penalty = 0.8 + (total_trades - 10) * 0.02
        else:
            tfqs_trade_penalty = 1.0

        # TFQS Raw Score
        tfqs_raw = (
            sqn_score_tf * 0.30 +
            calmar_score_tf * 0.25 +
            r_exp_score_tf * 0.20 +
            rr_score_tf * 0.15 +
            rf_score_tf * 0.10
        )

        # TFQS Final
        tfqs = tfqs_raw * tfqs_trade_penalty * wr_penalty_tf
        if not np.isfinite(tfqs):
            tfqs = 0.0

        # Trend Following Optimization Target
        max_allowed_dd_tf = 40.0
        min_trades_tf = 10

        if total_trades < min_trades_tf:
            trend_following_optimization_target = 0.0
        elif abs(max_drawdown) > max_allowed_dd_tf:
            trend_following_optimization_target = 0.0
        elif avg_r_multiple <= 0:
            trend_following_optimization_target = 0.0
        else:
            sqn_comp_tf = min(sqn / 4.0, 1.0)
            calmar_comp_tf = min(max(calmar_for_tf, 0) / 2.5, 1.0)
            r_exp_comp_tf = min(max(avg_r_multiple, 0) / 1.5, 1.0)
            rr_comp_tf = min(max(rr_ratio - 1.0, 0) / 3.0, 1.0)
            dd_comp_tf = max(1.0 - abs(max_drawdown) / max_allowed_dd_tf, 0.0)

            trend_following_optimization_target = (
                0.30 * sqn_comp_tf +
                0.25 * calmar_comp_tf +
                0.20 * r_exp_comp_tf +
                0.15 * rr_comp_tf +
                0.10 * dd_comp_tf
            )

        # ================================================================
        # MRTC METRICS (Trailing Callback Strategies)
        # ================================================================
        mrtc_optimizer = 0.0
        mrtc_raw = 0.0
        mrtc_partial_tp_rate = 0.0
        mrtc_trailing_efficiency = 0.0
        mrtc_trade_penalty = 0.0

        if total_trades >= 3 and 'reason' in trades_df.columns:
            reasons = trades_df['reason'].astype(str).str.lower()
            partial_tp_trades = int(reasons.str.contains('partial').sum())
            trailing_stop_trades = int(reasons.str.contains('trailing').sum())

            # Partial TP rate
            total_with_partial = partial_tp_trades + trailing_stop_trades
            mrtc_partial_tp_rate = (total_with_partial / total_trades * 100) if total_trades > 0 else 0

            # Trailing efficiency
            trailing_pnl = 0.0
            if 'pnl' in trades_df.columns:
                trailing_mask = reasons.str.contains('trailing')
                if trailing_mask.any():
                    trailing_pnl = float(trades_df.loc[trailing_mask, 'pnl'].sum())
                    if trailing_stop_trades > 0:
                        mrtc_trailing_efficiency = (trailing_pnl / trailing_stop_trades) / self.config.initial_capital * 100

            # Sortino score (25%)
            sortino_score_mrtc = min(max(sortino_ratio / 2.5, 0), 1.5)

            # DD score (20%)
            if abs(max_drawdown) < 5:
                dd_score_mrtc = 1.2
            elif abs(max_drawdown) < 10:
                dd_score_mrtc = 1.0
            elif abs(max_drawdown) < 15:
                dd_score_mrtc = 0.8 - (abs(max_drawdown) - 10) * 0.04
            elif abs(max_drawdown) < 20:
                dd_score_mrtc = 0.6 - (abs(max_drawdown) - 15) * 0.06
            else:
                dd_score_mrtc = max(0.3 - (abs(max_drawdown) - 20) * 0.03, 0.05)

            calmar_mrtc = (total_return / abs(max_drawdown)) if abs(max_drawdown) > 0 else 0
            dd_score_mrtc = min(dd_score_mrtc + min(calmar_mrtc / 3.0, 0.3), 1.5)

            # PF score (20%)
            pf_mrtc = profit_factor if profit_factor != float('inf') else 10.0
            if pf_mrtc > 4.0:
                pf_score_mrtc = 1.0 - (pf_mrtc - 4.0) * 0.05
            elif pf_mrtc < 1.0:
                pf_score_mrtc = pf_mrtc * 0.4
            elif pf_mrtc < 1.5:
                pf_score_mrtc = 0.4 + (pf_mrtc - 1.0) * 0.6
            else:
                pf_score_mrtc = 0.7 + (pf_mrtc - 1.5) * 0.2
            pf_score_mrtc = min(pf_score_mrtc, 1.3)

            # Trailing score (15%)
            if trailing_stop_trades > 0:
                if mrtc_trailing_efficiency > 1.0:
                    trailing_score_mrtc = min(0.8 + mrtc_trailing_efficiency * 0.1, 1.4)
                elif mrtc_trailing_efficiency > 0:
                    trailing_score_mrtc = 0.5 + mrtc_trailing_efficiency * 0.3
                else:
                    trailing_score_mrtc = max(0.3 + mrtc_trailing_efficiency * 0.1, 0.1)
            else:
                trailing_score_mrtc = 0.4

            # WR score (10%)
            if wr_decimal < 0.40:
                wr_score_mrtc = wr_decimal * 1.25
            elif wr_decimal > 0.85:
                wr_score_mrtc = 1.7 - wr_decimal
            elif wr_decimal > 0.75:
                wr_score_mrtc = 1.0 - (wr_decimal - 0.75) * 1.0
            elif wr_decimal < 0.55:
                wr_score_mrtc = 0.5 + (wr_decimal - 0.40) * 2.0
            else:
                wr_score_mrtc = 0.8 + (wr_decimal - 0.55) * 1.0

            # Consistency score (10%)
            if 'return_pct' in trades_df.columns:
                returns_std = float(trades_df['return_pct'].std())
                if returns_std < 2:
                    consistency_score_mrtc = 1.0
                elif returns_std < 5:
                    consistency_score_mrtc = 1.0 - (returns_std - 2) * 0.2
                else:
                    consistency_score_mrtc = max(0.4 - (returns_std - 5) * 0.05, 0.1)
            else:
                consistency_score_mrtc = 0.5

            # Trade penalty
            if total_trades < 10:
                mrtc_trade_penalty = 0.3
            elif total_trades < 20:
                mrtc_trade_penalty = 0.5 + (total_trades - 10) * 0.05
            elif total_trades < 40:
                mrtc_trade_penalty = 1.0
            else:
                mrtc_trade_penalty = 1.0 + min((total_trades - 40) * 0.005, 0.2)

            # Raw score
            mrtc_raw = (
                sortino_score_mrtc * 0.25 +
                dd_score_mrtc * 0.20 +
                pf_score_mrtc * 0.20 +
                trailing_score_mrtc * 0.15 +
                wr_score_mrtc * 0.10 +
                consistency_score_mrtc * 0.10
            )

            mrtc_optimizer = mrtc_raw * mrtc_trade_penalty
            if not np.isfinite(mrtc_optimizer):
                mrtc_optimizer = 0.0

        return {
            'total_trades': total_trades,  # Posiciones consolidadas (grupos cuentan como 1)
            'total_individual_trades': total_individual_trades,  # Trades individuales
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate_pct': win_rate,
            'profit_factor': profit_factor if profit_factor != float('inf') else 999.0,
            'total_return_pct': total_return,
            'max_drawdown_pct': max_drawdown,
            'final_capital': self.equity_curve[-1],
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'risk_reward_ratio': rr_ratio,
            'sharpe_ratio': sharpe_ratio,
            'sortino_ratio': sortino_ratio,
            'calmar_ratio': calmar_ratio,
            'omega_ratio': omega_ratio,
            'recovery_factor': recovery_factor,
            'adjusted_profit_factor': adjusted_profit_factor,
            'expectancy_per_trade': expectancy_per_trade,
            'omega_ratio_zero': omega_ratio_zero,
            'mean_reversion_score': mean_reversion_score,
            'mean_reversion_optimization_target': mean_reversion_optimization_target,
            'mrqs': mrqs,
            'mrqs_raw': mrqs_raw,
            'mrqs_trade_penalty': mrqs_trade_penalty,
            'buy_hold_return_pct': buy_hold_return,
            'strategy_vs_hold_pct': strategy_vs_hold,
            # Advanced composite metrics
            'sqn': sqn,
            'ulcer_index': ulcer_index,
            'ulcer_performance_index': ulcer_performance_index,
            'r_expectancy': r_expectancy,
            'r_multiple_mean': r_multiple_mean,
            'r_multiple_std': r_multiple_std,
            'lake_ratio': lake_ratio,
            'gain_to_pain_ratio': gain_to_pain_ratio,
            'weighted_composite_score': weighted_composite_score,
            # Trend following metrics
            'tfqs': tfqs,
            'tfqs_raw': tfqs_raw,
            'tfqs_trade_penalty': tfqs_trade_penalty,
            'trend_following_optimization_target': trend_following_optimization_target,
            'avg_r_multiple': avg_r_multiple,
            # MRTC metrics (trailing callback strategies)
            'mrtc_optimizer': mrtc_optimizer,
            'mrtc_raw': mrtc_raw,
            'mrtc_partial_tp_rate': mrtc_partial_tp_rate,
            'mrtc_trailing_efficiency': mrtc_trailing_efficiency,
            'mrtc_trade_penalty': mrtc_trade_penalty,
        }
