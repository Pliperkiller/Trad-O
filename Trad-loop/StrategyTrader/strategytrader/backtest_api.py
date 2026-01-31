"""
API de Backtest y Optimizacion para Trad-loop

Proporciona endpoints para:
- Listar estrategias disponibles
- Ejecutar backtests
- Ejecutar optimizaciones
- Consultar progreso y resultados

Uso:
    from strategytrader.backtest_api import register_backtest_routes
    register_backtest_routes(app)
"""

import sys
import time
import hashlib
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Callable, Tuple
from dataclasses import dataclass, field
from collections import OrderedDict
import threading

import pandas as pd
from fastapi import HTTPException
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# Asegurar que podemos importar los modulos de Trad-loop
TRAD_LOOP_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(TRAD_LOOP_ROOT))

from .job_manager import get_job_manager, JobType, JobStatus

# Intentar importar componentes de StrategyTrader
try:
    from .strategy import TradingStrategy, StrategyConfig
    from .strategy import (
        MovingAverageCrossoverStrategy,
        TrendFollowingEMAStrategy,
        MeanReversionLinearRegressionStrategy,
        MeanReversionLRLongOnlyStrategy,
        MeanReversionBBRSIStrategy,
        TrendFollowingMultiStrategy,
        MLTrendFollowingStrategy,
        MLRSILongStrategy,
        MLRSILongTrailingCallbackStrategy,
        MLRSIShortTrailingCallbackStrategy,
        RSILongParcialTrailingStrategy,
        RSILongParcialTrailingFilteredStrategy,
    )
    STRATEGY_AVAILABLE = True
except ImportError:
    STRATEGY_AVAILABLE = False
    logger.warning("Strategy module not available")

try:
    from .optimizer import StrategyOptimizer
    OPTIMIZER_AVAILABLE = True
except ImportError:
    OPTIMIZER_AVAILABLE = False
    logger.warning("Optimizer module not available")

# Intentar importar DataExtractor para datos OHLCV
try:
    from dataextractor.infrastructure.exchanges.ccxt_adapter import CCXTAdapter
    from dataextractor.domain import Timeframe
    DATA_AVAILABLE = True
except ImportError:
    DATA_AVAILABLE = False
    logger.warning("DataExtractor not available for backtest")


# ============ Cache de OHLCV (Persistente en Disco) ============


class OHLCVCache:
    """
    Cache persistente en disco para datos OHLCV.

    Almacena UN SOLO archivo por exchange/symbol/timeframe.
    Siempre carga el archivo existente y filtra al rango solicitado.
    Si el rango solicitado no está cubierto, descarga y reemplaza.

    Features:
    - Persistencia en disco (pickle)
    - Un solo archivo en la carpeta (se borra al guardar nuevo)
    - Filtrado automático al rango solicitado
    """

    def __init__(self, cache_dir: str = "cache-downloads"):
        self._cache_dir = Path(__file__).parent.parent / cache_dir
        self._cache_dir.mkdir(exist_ok=True)
        self._lock = threading.Lock()
        self._hits = 0
        self._misses = 0

    def _get_simple_filepath(self, exchange: str, symbol: str, timeframe: str) -> Path:
        """Genera ruta simple del archivo (sin fechas en el nombre)."""
        safe_symbol = symbol.replace("/", "-")
        filename = f"{exchange}_{safe_symbol}_{timeframe}.pkl"
        return self._cache_dir / filename

    def get(self, exchange: str, symbol: str, timeframe: str,
            start: str, end: str, copy: bool = True) -> Optional[Any]:
        """
        Obtiene datos del cache si existen y cubren el rango solicitado.

        Args:
            exchange: ID del exchange
            symbol: Par de trading
            timeframe: Timeframe
            start: Fecha inicio (ISO format)
            end: Fecha fin (ISO format)
            copy: Si True, retorna copia del DataFrame

        Returns:
            DataFrame con datos OHLCV filtrados al rango, o None si no hay cache válido
        """
        filepath = self._get_simple_filepath(exchange, symbol, timeframe)
        requested_start = pd.Timestamp(start)
        requested_end = pd.Timestamp(end)

        with self._lock:
            if not filepath.exists():
                self._misses += 1
                return None

            try:
                data = pd.read_pickle(filepath)

                if not isinstance(data.index, pd.DatetimeIndex) or len(data) == 0:
                    self._misses += 1
                    return None

                # Normalizar timezones para comparación
                idx = data.index
                req_start = requested_start
                req_end = requested_end

                if idx.tz is not None:
                    if req_start.tz is None:
                        req_start = req_start.tz_localize(idx.tz)
                    if req_end.tz is None:
                        req_end = req_end.tz_localize(idx.tz)
                else:
                    if req_start.tz is not None:
                        req_start = req_start.tz_localize(None)
                    if req_end.tz is not None:
                        req_end = req_end.tz_localize(None)

                # Verificar si el cache cubre el rango solicitado
                cache_start = idx.min()
                cache_end = idx.max()

                if cache_start <= req_start and cache_end >= req_end:
                    # Cache cubre el rango - filtrar y retornar
                    filtered = data.loc[req_start:req_end]
                    self._hits += 1
                    logger.info(f"[CACHE HIT] {filepath.name} - {len(filtered)} velas (de {len(data)} en cache)")
                    return filtered.copy() if copy else filtered
                else:
                    # Cache no cubre el rango completo
                    logger.debug(f"[CACHE MISS] Rango no cubierto. Cache: {cache_start} a {cache_end}, Solicitado: {req_start} a {req_end}")
                    self._misses += 1
                    return None

            except Exception as e:
                logger.warning(f"Error leyendo cache {filepath}: {e}")
                filepath.unlink(missing_ok=True)
                self._misses += 1
                return None

    def set(self, exchange: str, symbol: str, timeframe: str,
            start: str, end: str, data: Any) -> None:
        """
        Almacena datos en el cache (disco).

        IMPORTANTE: Borra TODOS los archivos anteriores antes de guardar,
        manteniendo solo el archivo más reciente en la carpeta.
        """
        filepath = self._get_simple_filepath(exchange, symbol, timeframe)

        with self._lock:
            try:
                # Borrar todos los archivos .pkl anteriores
                deleted_count = 0
                for old_file in self._cache_dir.glob("*.pkl"):
                    try:
                        old_file.unlink()
                        deleted_count += 1
                    except Exception as e:
                        logger.warning(f"Error eliminando {old_file}: {e}")

                if deleted_count > 0:
                    logger.debug(f"[CACHE] Eliminados {deleted_count} archivos anteriores")

                # Guardar nuevo archivo
                data.to_pickle(filepath)
                size_mb = filepath.stat().st_size / (1024 * 1024)
                logger.info(f"[CACHE SET] {filepath.name} ({size_mb:.2f} MB) - {len(data)} velas")
            except Exception as e:
                logger.error(f"Error guardando cache {filepath}: {e}")

    def clear(self) -> int:
        """
        Elimina todos los archivos de cache.

        Returns:
            Número de archivos eliminados
        """
        with self._lock:
            count = 0
            for filepath in self._cache_dir.glob("*.pkl"):
                try:
                    filepath.unlink()
                    count += 1
                except Exception as e:
                    logger.warning(f"Error eliminando {filepath}: {e}")

            if count > 0:
                self._hits = 0
                self._misses = 0
                logger.info(f"Cache cleared: {count} files deleted")
            return count

    def stats(self) -> Dict[str, Any]:
        """Retorna estadísticas del cache en disco."""
        with self._lock:
            files = list(self._cache_dir.glob("*.pkl"))
            total_size = sum(f.stat().st_size for f in files) / (1024 * 1024)
            total = self._hits + self._misses
            hit_rate = (self._hits / total * 100) if total > 0 else 0

            return {
                "files": len(files),
                "size_mb": round(total_size, 2),
                "cache_dir": str(self._cache_dir),
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": f"{hit_rate:.1f}%",
            }


# Instancia global del cache en disco
_ohlcv_cache = OHLCVCache(cache_dir="cache-downloads")


def get_ohlcv_cache() -> OHLCVCache:
    """Obtiene la instancia del cache de OHLCV"""
    return _ohlcv_cache


# ============ Modelos Pydantic ============

class StrategyParameter(BaseModel):
    """Definicion de un parametro de estrategia"""
    name: str
    type: str  # 'int', 'float', 'bool', 'str'
    default: Any
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    step: Optional[float] = None
    description: str = ""


class StrategyDefinition(BaseModel):
    """Definicion de una estrategia disponible"""
    id: str
    name: str
    description: str
    parameters: List[StrategyParameter]


class OHLCVCandle(BaseModel):
    """Vela OHLCV para datos locales"""
    timestamp: str  # ISO format
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0


class BacktestRequest(BaseModel):
    """Request para ejecutar un backtest"""
    strategy_id: str
    exchange: str
    symbol: str
    timeframe: str
    start_date: str  # ISO format
    end_date: str    # ISO format
    initial_capital: float = 10000.0
    maker_fee: float = 0.1  # Fee para órdenes limit (%)
    taker_fee: float = 0.1  # Fee para órdenes market (%)
    slippage: float = 0.05
    parameters: Dict[str, Any] = {}
    # Datos OHLCV locales (si se proporcionan, no se descargan del exchange)
    ohlcv_data: Optional[List[OHLCVCandle]] = None


class BacktestJobResponse(BaseModel):
    """Response al crear un job de backtest"""
    job_id: str
    status: str
    message: str


class OptimizationRequest(BaseModel):
    """Request para ejecutar una optimizacion"""
    strategy_id: str
    exchange: str
    symbol: str
    timeframe: str
    start_date: str
    end_date: str
    initial_capital: float = 10000.0
    maker_fee: float = 0.1  # Fee para órdenes limit (%)
    taker_fee: float = 0.1  # Fee para órdenes market (%)
    slippage: float = 0.05
    method: str = "grid"  # grid, random, bayesian, genetic, walk_forward
    objective_metric: str = "sharpe_ratio"
    parameters: List[Dict[str, Any]]  # [{name, min, max, step}]
    max_iterations: int = 100
    train_split: float = 1.0  # Porcentaje de datos para entrenamiento (0.0 - 1.0)
    # Parámetros de Walk-Forward
    n_splits: int = 5  # Número de splits para walk-forward
    anchored: bool = True  # Si True, ventana de train se expande. Si False, rolling
    gap: int = 0  # Filas de separación entre train y test
    # Datos OHLCV locales (si se proporcionan, no se descargan del exchange)
    ohlcv_data: Optional[List[OHLCVCandle]] = None


class JobStatusResponse(BaseModel):
    """Response con estado de un job"""
    job_id: str
    type: str
    status: str
    progress: Dict[str, Any]
    result: Optional[Dict[str, Any]] = None
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None


# ============ Registro de Estrategias ============

# Estrategias disponibles para backtest/optimizacion
_available_strategies: Dict[str, Dict[str, Any]] = {}


def register_strategy_class(
    strategy_id: str,
    strategy_class: type,
    name: str,
    description: str,
    parameters: List[Dict[str, Any]]
):
    """
    Registra una clase de estrategia para que este disponible via API.

    Args:
        strategy_id: ID unico de la estrategia
        strategy_class: Clase de la estrategia (debe heredar de TradingStrategy)
        name: Nombre para mostrar
        description: Descripcion de la estrategia
        parameters: Lista de parametros configurables
    """
    _available_strategies[strategy_id] = {
        "class": strategy_class,
        "name": name,
        "description": description,
        "parameters": parameters
    }


def get_strategy_class(strategy_id: str):
    """Obtiene la clase de estrategia por ID"""
    if strategy_id not in _available_strategies:
        return None
    return _available_strategies[strategy_id]["class"]


# ============ Funciones de Ejecucion ============

def fetch_ohlcv_data(exchange: str, symbol: str, timeframe: str, start: str, end: str, warmup_candles: int = 1000):
    """
    Obtiene datos OHLCV para backtest.

    Utiliza cache interno para evitar descargas redundantes.

    Args:
        warmup_candles: Numero de velas adicionales a obtener antes del rango para
                        warmup de indicadores (EMA, RSI, MACD, ML models, etc.). Default: 1000
    """
    if not DATA_AVAILABLE:
        raise RuntimeError("DataExtractor not available")

    # Mapear timeframe a minutos para calcular warmup
    timeframe_minutes = {
        "1m": 1,
        "5m": 5,
        "15m": 15,
        "30m": 30,
        "1h": 60,
        "2h": 120,
        "4h": 240,
        "1d": 1440,
        "1w": 10080,
    }

    start_dt = datetime.fromisoformat(start.replace('Z', '+00:00'))
    end_dt = datetime.fromisoformat(end.replace('Z', '+00:00'))

    # Calcular fecha inicio extendida para warmup de indicadores
    if warmup_candles > 0 and timeframe in timeframe_minutes:
        warmup_minutes = warmup_candles * timeframe_minutes[timeframe]
        extended_start_dt = start_dt - timedelta(minutes=warmup_minutes)
    else:
        extended_start_dt = start_dt

    # Crear key para cache con el rango extendido
    cache_start = extended_start_dt.isoformat()
    cache_end = end_dt.isoformat()

    # Intentar obtener del cache
    cache = get_ohlcv_cache()
    cached_df = cache.get(exchange, symbol, timeframe, cache_start, cache_end)

    if cached_df is not None:
        logger.debug(f"[CACHE HIT] {exchange}:{symbol}:{timeframe}")
        return cached_df

    logger.debug(f"[CACHE MISS] {exchange}:{symbol}:{timeframe} - Descargando...")

    # Mapear timeframe string a enum
    timeframe_map = {
        "1m": Timeframe.ONE_MINUTE,
        "5m": Timeframe.FIVE_MINUTES,
        "15m": Timeframe.FIFTEEN_MINUTES,
        "30m": Timeframe.THIRTY_MINUTES,
        "1h": Timeframe.ONE_HOUR,
        "2h": Timeframe.TWO_HOURS,
        "4h": Timeframe.FOUR_HOURS,
        "1d": Timeframe.ONE_DAY,
        "1w": Timeframe.ONE_WEEK,
    }

    tf_enum = timeframe_map.get(timeframe)
    if not tf_enum:
        raise ValueError(f"Timeframe {timeframe} not supported")

    adapter = CCXTAdapter(exchange)
    df = adapter.fetch_ohlcv(symbol, tf_enum, extended_start_dt, end_dt)

    # Usar timestamp como índice para que el backtest tenga los tiempos correctos
    if 'timestamp' in df.columns:
        df = df.set_index('timestamp')

    # Guardar en cache
    cache.set(exchange, symbol, timeframe, cache_start, cache_end, df)

    return df


def convert_local_ohlcv_to_dataframe(ohlcv_data: List[Dict]) -> pd.DataFrame:
    """
    Convierte datos OHLCV locales (desde CSV importado) a DataFrame.

    Args:
        ohlcv_data: Lista de diccionarios con campos timestamp, open, high, low, close, volume

    Returns:
        DataFrame con índice de timestamp y columnas OHLCV
    """
    df = pd.DataFrame([{
        'timestamp': pd.to_datetime(c['timestamp']),
        'open': c['open'],
        'high': c['high'],
        'low': c['low'],
        'close': c['close'],
        'volume': c.get('volume', 0)
    } for c in ohlcv_data])
    df.set_index('timestamp', inplace=True)
    return df


def run_backtest(params: Dict[str, Any], progress_callback: Callable) -> Dict[str, Any]:
    """
    Ejecuta un backtest.

    Esta funcion se ejecuta en un thread pool.
    """
    progress_callback(0, 100, "Iniciando backtest...")

    strategy_id = params["strategy_id"]
    strategy_class = get_strategy_class(strategy_id)

    if not strategy_class:
        raise ValueError(f"Strategy {strategy_id} not found")

    progress_callback(10, 100, "Obteniendo datos OHLCV...")

    # Verificar si hay datos locales (CSV importado)
    if params.get("ohlcv_data"):
        logger.info(f"[BACKTEST] Usando {len(params['ohlcv_data'])} velas de datos locales")
        df = convert_local_ohlcv_to_dataframe(params["ohlcv_data"])
    else:
        # Obtener datos desde exchange
        df = fetch_ohlcv_data(
            params["exchange"],
            params["symbol"],
            params["timeframe"],
            params["start_date"],
            params["end_date"]
        )

    if df.empty:
        raise ValueError("No data available for the specified range")

    progress_callback(30, 100, "Configurando estrategia...")

    # Crear configuracion
    config = StrategyConfig(
        symbol=params["symbol"],
        timeframe=params["timeframe"],
        initial_capital=params["initial_capital"],
        maker_fee=params.get("maker_fee", 0.1),
        taker_fee=params.get("taker_fee", 0.1),
        slippage=params["slippage"],
        risk_per_trade=2.0,
        max_positions=1,
    )

    # Crear instancia de estrategia con parametros
    strategy_params = params.get("parameters", {})
    strategy = strategy_class(config, **strategy_params)

    progress_callback(40, 100, "Cargando datos...")

    # Cargar datos
    strategy.load_data(df)

    # Calcular barras de warmup para que Buy & Hold use el rango real del usuario
    if not params.get("ohlcv_data") and params.get("start_date"):
        try:
            start_dt = pd.Timestamp(params["start_date"])
            if isinstance(strategy.data.index, pd.DatetimeIndex):
                idx = strategy.data.index
                # Normalizar timezones para comparación
                if idx.tz is not None and start_dt.tz is None:
                    start_dt = start_dt.tz_localize(idx.tz)
                elif idx.tz is None and start_dt.tz is not None:
                    start_dt = start_dt.tz_localize(None)
                warmup_mask = idx < start_dt
                strategy.warmup_bars = int(warmup_mask.sum())
        except Exception as e:
            logger.warning(f"Could not calculate warmup_bars for Buy & Hold: {e}")

    progress_callback(50, 100, "Ejecutando backtest...")

    # Ejecutar backtest
    strategy.backtest()

    progress_callback(90, 100, "Calculando metricas...")

    # Obtener resultados
    metrics = strategy.get_performance_metrics()
    trades = strategy.closed_trades
    equity_curve = strategy.equity_curve

    # Convertir trades a formato serializable
    trades_data = []
    for i, t in enumerate(trades):
        entry_time = t['entry_time']
        exit_time = t['exit_time']

        if hasattr(entry_time, 'isoformat'):
            entry_time = entry_time.isoformat()
        if hasattr(exit_time, 'isoformat'):
            exit_time = exit_time.isoformat()

        trades_data.append({
            "id": i,
            "entry_time": entry_time,
            "exit_time": exit_time,
            "entry_price": t['entry_price'],
            "exit_price": t['exit_price'],
            "quantity": t['quantity'],
            "position_type": t.get('position_type', 'LONG'),
            "pnl": t['pnl'],
            "return_pct": t['return_pct'],
            "reason": t['reason'],
            # Detalles de comisiones
            "commission_total": t.get('commission_total'),
            "commission_entry": t.get('commission_entry'),
            "commission_entry_type": t.get('commission_entry_type'),
            "commission_exit": t.get('commission_exit'),
            "commission_exit_type": t.get('commission_exit_type'),
            # Campos adicionales para exportación CSV
            "entry_equity": t.get('entry_equity'),
            "exit_equity": t.get('exit_equity'),
            "stop_loss_price": t.get('stop_loss_price'),
            "take_profit_price": t.get('take_profit_price'),
            "bars_open": t.get('bars_open'),
            "cumulative_pnl": t.get('cumulative_pnl'),
            # Campos para trades parciales (vinculación de grupo)
            "is_partial": t.get('is_partial', False),
            "parent_trade_id": t.get('parent_trade_id'),
            "partial_sequence": t.get('partial_sequence', 1),
            "group_id": t.get('group_id'),
        })

    progress_callback(100, 100, "Backtest completado")

    return {
        "metrics": metrics,
        "trades": trades_data,
        "equity_curve": equity_curve,
        "total_trades": len(trades),
        "data_points": len(df),
    }


def run_optimization(params: Dict[str, Any], progress_callback: Callable) -> Dict[str, Any]:
    """
    Ejecuta una optimizacion de parametros.

    Esta funcion se ejecuta en un thread pool.
    """
    if not OPTIMIZER_AVAILABLE:
        raise RuntimeError("Optimizer not available")

    progress_callback(0, 100, "Iniciando optimizacion...")

    strategy_id = params["strategy_id"]
    strategy_class = get_strategy_class(strategy_id)

    if not strategy_class:
        raise ValueError(f"Strategy {strategy_id} not found")

    progress_callback(1, 100, "Obteniendo datos OHLCV...")

    # Verificar si hay datos locales (CSV importado)
    if params.get("ohlcv_data"):
        logger.info(f"[OPTIMIZER] Usando {len(params['ohlcv_data'])} velas de datos locales")
        df = convert_local_ohlcv_to_dataframe(params["ohlcv_data"])
    else:
        # Obtener datos desde exchange
        df = fetch_ohlcv_data(
            params["exchange"],
            params["symbol"],
            params["timeframe"],
            params["start_date"],
            params["end_date"]
        )

    if df.empty:
        raise ValueError("No data available for the specified range")

    # Aplicar train/test split
    train_split = params.get("train_split", 0.7)
    if train_split < 1.0:
        split_idx = int(len(df) * train_split)
        # Usar .copy() para evitar problemas con vistas
        # y .reset_index(drop=False) para mantener timestamp como columna si es necesario
        train_df = df.iloc[:split_idx].copy()
        test_df = df.iloc[split_idx:].copy()
        progress_callback(2, 100, f"Split: {len(train_df)} train / {len(test_df)} test")
    else:
        train_df = df.copy()
        test_df = None

    progress_callback(3, 100, "Configurando optimizador...")

    # Crear configuracion base
    config_template = {
        "symbol": params["symbol"],
        "timeframe": params["timeframe"],
        "initial_capital": params["initial_capital"],
        "maker_fee": params.get("maker_fee", 0.1),
        "taker_fee": params.get("taker_fee", 0.1),
        "slippage": params.get("slippage", 0.05),
        "risk_per_trade": 2.0,
        "max_positions": 1,
    }

    # Calcular barras de warmup para el optimizador
    opt_warmup_bars = 0
    if not params.get("ohlcv_data") and params.get("start_date"):
        try:
            start_dt = pd.Timestamp(params["start_date"])
            if isinstance(train_df.index, pd.DatetimeIndex):
                idx = train_df.index
                if idx.tz is not None and start_dt.tz is None:
                    start_dt = start_dt.tz_localize(idx.tz)
                elif idx.tz is None and start_dt.tz is not None:
                    start_dt = start_dt.tz_localize(None)
                warmup_mask = idx < start_dt
                opt_warmup_bars = int(warmup_mask.sum())
        except Exception as e:
            logger.warning(f"Could not calculate warmup_bars for optimizer: {e}")

    # Crear optimizador (usar datos de entrenamiento)
    optimizer = StrategyOptimizer(
        strategy_class=strategy_class,
        data=train_df,
        config_template=config_template,
        objective_metric=params["objective_metric"],
        warmup_bars=opt_warmup_bars
    )

    # Obtener definicion de estrategia para lookup de tipos de parametros
    strategy_def = _available_strategies.get(strategy_id, {})
    strategy_params = strategy_def.get("parameters", [])
    # Usar 'or "int"' para manejar casos donde type existe pero es None
    param_type_lookup = {p["name"]: p.get("type") or "int" for p in strategy_params}

    # Agregar parametros a optimizar
    logger.info(f"[OPTIMIZER] Configurando {len(params['parameters'])} parámetros")
    for param_def in params["parameters"]:
        param_name = param_def["name"]
        # Buscar tipo en la definicion de estrategia, luego en el request, default a int
        param_type = param_type_lookup.get(param_name) or param_def.get("type") or "int"
        low = param_def.get("min", 5)
        high = param_def.get("max", 50)
        step = param_def.get("step", 1)
        logger.debug(f"  Parámetro {param_name}: type={param_type}, min={low}, max={high}, step={step}")
        optimizer.add_parameter(
            name=param_name,
            param_type=param_type,
            low=low,
            high=high,
            step=step
        )

    # Detectar cores disponibles
    import os
    available_cores = os.cpu_count() or 4
    effective_cores = max(1, available_cores - 1)  # Dejar 1 para el sistema

    progress_callback(5, 100, f"Ejecutando optimizacion ({params['method']}) con {effective_cores} cores...")
    logger.info(f"[OPTIMIZER] Método: {params['method']}, Cores: {effective_cores}/{available_cores}")

    # Ejecutar optimizacion segun metodo
    method = params["method"]
    max_iter = params["max_iterations"]

    # Crear callback de progreso para el optimizador
    iteration_count = [0]

    def opt_progress(current, total):
        iteration_count[0] = current
        # Iteraciones van del 5% al 95% (90% del progreso total)
        pct = 5 + int((current / max(total, 1)) * 90)
        progress_callback(pct, 100, f"Iteracion {current}/{total}")

    # Usar todos los cores disponibles (-1 = auto)
    n_jobs = -1

    if method == "grid":
        result = optimizer.grid_search(progress_callback=opt_progress)
    elif method == "random":
        result = optimizer.random_search(n_iter=max_iter, progress_callback=opt_progress, n_jobs=n_jobs)
    elif method == "bayesian":
        result = optimizer.bayesian_optimization(n_calls=max_iter, progress_callback=opt_progress, n_jobs=n_jobs)
    elif method == "genetic":
        result = optimizer.genetic_algorithm(
            population_size=min(20, max_iter // 5),
            max_generations=max_iter // 20,
            progress_callback=opt_progress,
            n_jobs=n_jobs
        )
    elif method == "composite":
        result = optimizer.composite_optimization(
            n_total=max_iter,
            exploration_ratio=0.6,
            exploration_method='random',
            top_k_seeds=5,
            progress_callback=opt_progress,
            n_jobs=n_jobs
        )
    elif method == "walk_forward":
        # Walk-Forward usa el dataset completo (sin train/test split previo)
        # ya que hace su propia división interna
        n_splits = params.get("n_splits", 5)
        anchored = params.get("anchored", True)
        gap = params.get("gap", 0)

        # Determinar método de optimización interno (usar random por defecto)
        internal_method = "random"

        result = optimizer.walk_forward_advanced(
            optimization_method=internal_method,
            n_splits=n_splits,
            train_pct=0.6,  # 60% inicial para train
            n_iter=max_iter,
            anchored=anchored,
            gap=gap,
            min_train_rows=100,
            min_test_rows=50,
            track_params=True,
            verbose=False
        )
    else:
        raise ValueError(f"Unknown optimization method: {method}")

    progress_callback(95, 100, "Procesando resultados...")

    # Convertir DataFrame a lista de diccionarios si es necesario
    # (pandas ya importado globalmente como pd)
    import math

    def sanitize_value(v):
        """Reemplaza inf/-inf/nan con None para JSON"""
        if isinstance(v, float):
            if math.isnan(v) or math.isinf(v):
                return None
        return v

    def sanitize_dict(d):
        """Sanitiza todos los valores de un diccionario"""
        return {k: sanitize_value(v) for k, v in d.items()}

    # Extraer resultados (diferente para walk_forward)
    if method == "walk_forward":
        # WalkForwardResult tiene estructura diferente
        best_params = result.best_params if result.best_params else {}
        best_score = result.avg_oos_score  # Usar promedio OOS como score
        # splits_results contiene los resultados por split
        all_results_raw = result.splits_results
        # Agregar métricas adicionales de walk-forward
        wf_metrics = {
            "robustness_score": result.robustness_score,
            "consistency_ratio": result.consistency_ratio,
            "avg_is_score": result.avg_is_score,
            "avg_oos_score": result.avg_oos_score,
            "n_splits": result.n_splits,
            "aggregated_metrics": sanitize_dict(result.aggregated_metrics) if result.aggregated_metrics else {},
        }
    else:
        best_params = result.best_params if hasattr(result, 'best_params') else {}
        best_score = result.best_score if hasattr(result, 'best_score') else 0
        all_results_raw = result.all_results if hasattr(result, 'all_results') else []
        wf_metrics = None

    if isinstance(all_results_raw, pd.DataFrame):
        # Reemplazar inf/nan antes de convertir
        all_results_raw = all_results_raw.replace([float('inf'), float('-inf')], None)
        all_results = all_results_raw.head(100).to_dict('records')
    elif isinstance(all_results_raw, list):
        all_results = [sanitize_dict(r) if isinstance(r, dict) else r for r in all_results_raw[:100]]
    else:
        all_results = []

    # Sanitizar best_score
    best_score = sanitize_value(best_score) or 0

    # ============ VALIDACIÓN EN TEST SET ============
    # Walk-forward hace su propia validación interna, no necesita validación externa
    test_metrics = None
    train_metrics = None

    if method != "walk_forward" and test_df is not None and len(test_df) > 0 and best_params:
        progress_callback(93, 100, "Validando en datos de test...")

        try:
            # Backtest en TRAIN con mejores parámetros
            logger.debug(f"train_df shape: {train_df.shape}, index type: {type(train_df.index)}")
            logger.debug(f"test_df shape: {test_df.shape}, index type: {type(test_df.index)}")
            logger.debug(f"best_params: {best_params}")

            train_config = StrategyConfig(
                symbol=params["symbol"],
                timeframe=params["timeframe"],
                initial_capital=params["initial_capital"],
                maker_fee=params.get("maker_fee", 0.1),
                taker_fee=params.get("taker_fee", 0.1),
                slippage=params.get("slippage", 0.05),
                risk_per_trade=2.0,
                max_positions=1,
            )
            train_strategy = strategy_class(train_config, **best_params)
            logger.debug("Loading train data...")
            train_strategy.load_data(train_df)
            logger.debug("Running train backtest...")
            train_strategy.backtest()
            logger.debug("Getting train metrics...")
            train_metrics_raw = train_strategy.get_performance_metrics()
            train_metrics = sanitize_dict(train_metrics_raw)
            logger.debug(f"Train metrics: {train_metrics}")

            progress_callback(96, 100, "Ejecutando backtest en test...")

            # Backtest en TEST con mejores parámetros
            test_config = StrategyConfig(
                symbol=params["symbol"],
                timeframe=params["timeframe"],
                initial_capital=params["initial_capital"],
                maker_fee=params.get("maker_fee", 0.1),
                taker_fee=params.get("taker_fee", 0.1),
                slippage=params.get("slippage", 0.05),
                risk_per_trade=2.0,
                max_positions=1,
            )
            test_strategy = strategy_class(test_config, **best_params)
            logger.debug("Loading test data...")
            test_strategy.load_data(test_df)
            logger.debug("Running test backtest...")
            test_strategy.backtest()
            logger.debug("Getting test metrics...")
            test_metrics_raw = test_strategy.get_performance_metrics()
            test_metrics = sanitize_dict(test_metrics_raw)
            logger.debug(f"Test metrics: {test_metrics}")

        except Exception as e:
            import traceback
            logger.error(f"Error en validación test: {e}")
            logger.debug(f"Traceback: {traceback.format_exc()}")
            test_metrics = {"error": str(e)}
            train_metrics = {"error": str(e)}

    progress_callback(100, 100, "Optimizacion completada")

    # Obtener iteraciones del resultado o del contador
    iterations = iteration_count[0]
    if hasattr(result, 'iterations') and result.iterations > 0:
        iterations = result.iterations
    elif len(all_results) > 0:
        iterations = len(all_results)

    result_data = {
        "best_params": best_params,
        "best_score": best_score,
        "method": method,
        "iterations": iterations,
        "all_results": all_results,
        "objective_metric": params["objective_metric"],
        "train_split": train_split,
        "train_samples": len(train_df),
        "test_samples": len(test_df) if test_df is not None else 0,
        "train_metrics": train_metrics,
        "test_metrics": test_metrics,
    }

    # Agregar métricas específicas de walk-forward
    if wf_metrics:
        result_data["walk_forward"] = wf_metrics

    return result_data


# ============ Registro de Rutas ============

def _register_all_strategies():
    """
    Registra todas las estrategias disponibles.

    Funcion independiente de FastAPI para que pueda ser importada
    desde el CLI u otros modulos sin levantar el servidor.
    """
    if not STRATEGY_AVAILABLE:
        return

    try:
        register_strategy_class(
            strategy_id="ma_crossover",
            strategy_class=MovingAverageCrossoverStrategy,
            name="Moving Average Crossover",
            description="Estrategia basada en cruce de medias moviles con filtro RSI",
            parameters=[
                {"name": "fast_period", "type": "int", "default": 10, "min_value": 5, "max_value": 50, "step": 1, "description": "Periodo de la EMA rapida"},
                {"name": "slow_period", "type": "int", "default": 30, "min_value": 20, "max_value": 200, "step": 5, "description": "Periodo de la EMA lenta"},
                {"name": "rsi_period", "type": "int", "default": 14, "min_value": 5, "max_value": 50, "step": 1, "description": "Periodo del RSI"},
                {"name": "rsi_lower_bound", "type": "int", "default": 30, "min_value": 10, "max_value": 50, "step": 5, "description": "Limite inferior RSI para BUY"},
                {"name": "rsi_upper_bound", "type": "int", "default": 70, "min_value": 50, "max_value": 90, "step": 5, "description": "Limite superior RSI para BUY"},
                {"name": "rsi_sell_threshold", "type": "int", "default": 80, "min_value": 70, "max_value": 95, "step": 5, "description": "Umbral RSI para SELL forzado"},
            ]
        )
    except ImportError:
        pass

    try:
        register_strategy_class(
            strategy_id="trend_following_ema",
            strategy_class=TrendFollowingEMAStrategy,
            name="Trend Following EMA",
            description="Estrategia de seguimiento de tendencia con Triple EMA (21/55/200) y filtro ADX. Soporta entradas por cruce o pullback.",
            parameters=[
                {"name": "ema_fast", "type": "int", "default": 21, "min_value": 5, "max_value": 50, "step": 1, "description": "Periodo de la EMA rapida (tendencia corta)"},
                {"name": "ema_medium", "type": "int", "default": 55, "min_value": 20, "max_value": 100, "step": 5, "description": "Periodo de la EMA intermedia (tendencia media)"},
                {"name": "ema_slow", "type": "int", "default": 200, "min_value": 100, "max_value": 300, "step": 10, "description": "Periodo de la EMA lenta (tendencia principal)"},
                {"name": "adx_period", "type": "int", "default": 14, "min_value": 7, "max_value": 28, "step": 1, "description": "Periodo del ADX"},
                {"name": "adx_threshold", "type": "int", "default": 25, "min_value": 15, "max_value": 35, "step": 5, "description": "Umbral minimo de ADX para confirmar tendencia"},
                {"name": "atr_period", "type": "int", "default": 14, "min_value": 7, "max_value": 28, "step": 1, "description": "Periodo del ATR para stops dinamicos"},
                {"name": "atr_sl_multiplier", "type": "float", "default": 2.0, "min_value": 1.0, "max_value": 4.0, "step": 0.5, "description": "Multiplicador ATR para stop loss"},
                {"name": "risk_reward_1", "type": "float", "default": 1.5, "min_value": 1.0, "max_value": 3.0, "step": 0.5, "description": "Ratio riesgo:beneficio para Take Profit 1"},
                {"name": "risk_reward_2", "type": "float", "default": 3.0, "min_value": 1.5, "max_value": 5.0, "step": 0.5, "description": "Ratio riesgo:beneficio para Take Profit 2"},
            ]
        )
    except ImportError:
        pass

    try:
        register_strategy_class(
            strategy_id="mean_reversion_lr",
            strategy_class=MeanReversionLinearRegressionStrategy,
            name="Mean Reversion Linear Regression",
            description="Estrategia de reversion a la media usando regresion lineal. Opera cuando el precio se desvia significativamente de la linea de regresion en mercados laterales (R² bajo).",
            parameters=[
                {"name": "lr_period", "type": "int", "default": 20, "min_value": 10, "max_value": 50, "step": 5, "description": "Periodos para calcular regresion lineal"},
                {"name": "entry_zscore", "type": "float", "default": 2.0, "min_value": 1.5, "max_value": 3.0, "step": 0.25, "description": "Z-score minimo para entrar (desviacion de la linea)"},
                {"name": "exit_zscore", "type": "float", "default": 0.5, "min_value": 0.0, "max_value": 1.0, "step": 0.1, "description": "Z-score para salir (precio volvio a la linea)"},
                {"name": "max_r2", "type": "float", "default": 0.4, "min_value": 0.2, "max_value": 0.6, "step": 0.05, "description": "Maximo R² permitido (filtra mercados en tendencia)"},
                {"name": "max_slope_pct", "type": "float", "default": 0.3, "min_value": 0.1, "max_value": 0.5, "step": 0.05, "description": "Maxima pendiente normalizada (%) permitida"},
                {"name": "atr_period", "type": "int", "default": 14, "min_value": 7, "max_value": 28, "step": 1, "description": "Periodo del ATR para stop loss"},
                {"name": "atr_sl_multiplier", "type": "float", "default": 0.5, "min_value": 0.1, "max_value": 2.0, "step": 0.1, "description": "Multiplicador ATR para stop loss"},
                {"name": "tp1_ratio", "type": "float", "default": 1.5, "min_value": 1.0, "max_value": 3.0, "step": 0.5, "description": "Ratio riesgo:beneficio para Take Profit"},
                {"name": "require_candle_confirmation", "type": "bool", "default": False, "description": "Requerir vela de confirmacion para entrar (puede reducir senales)"},
                {"name": "regime_stability_lookback", "type": "int", "default": 5, "min_value": 2, "max_value": 15, "step": 1, "description": "Barras para validar estabilidad del regimen lateral (reduce falsos positivos)"},
                {"name": "min_bars_between_trades", "type": "int", "default": 3, "min_value": 0, "max_value": 10, "step": 1, "description": "Cooldown entre trades para evitar sobre-operar el mismo movimiento"},
            ]
        )
    except ImportError:
        pass

    try:
        register_strategy_class(
            strategy_id="mean_reversion_lr_long",
            strategy_class=MeanReversionLRLongOnlyStrategy,
            name="Mean Reversion LR (Long Only)",
            description="Version solo-longs de la estrategia Mean Reversion LR. Ideal para mercados spot donde no se pueden hacer shorts. Opera comprando cuando el precio se desvia hacia abajo de la linea de regresion.",
            parameters=[
                {"name": "lr_period", "type": "int", "default": 20, "min_value": 10, "max_value": 50, "step": 5, "description": "Periodos para calcular regresion lineal"},
                {"name": "entry_zscore", "type": "float", "default": 2.0, "min_value": 1.5, "max_value": 3.0, "step": 0.25, "description": "Z-score minimo para entrar LONG"},
                {"name": "exit_zscore", "type": "float", "default": 0.5, "min_value": 0.0, "max_value": 1.0, "step": 0.1, "description": "Z-score para salir (precio volvio a la linea)"},
                {"name": "max_r2", "type": "float", "default": 0.4, "min_value": 0.2, "max_value": 0.6, "step": 0.05, "description": "Maximo R² permitido (filtra mercados en tendencia)"},
                {"name": "max_slope_pct", "type": "float", "default": 0.3, "min_value": 0.1, "max_value": 0.5, "step": 0.05, "description": "Maxima pendiente normalizada (%) permitida"},
                {"name": "atr_period", "type": "int", "default": 14, "min_value": 7, "max_value": 28, "step": 1, "description": "Periodo del ATR para stop loss"},
                {"name": "atr_sl_multiplier", "type": "float", "default": 0.5, "min_value": 0.1, "max_value": 2.0, "step": 0.1, "description": "Multiplicador ATR para stop loss"},
                {"name": "tp1_ratio", "type": "float", "default": 1.5, "min_value": 1.0, "max_value": 3.0, "step": 0.5, "description": "Ratio riesgo:beneficio para Take Profit"},
                {"name": "require_candle_confirmation", "type": "bool", "default": False, "description": "Requerir vela de confirmacion para entrar"},
                {"name": "regime_stability_lookback", "type": "int", "default": 5, "min_value": 2, "max_value": 15, "step": 1, "description": "Barras para validar estabilidad del regimen lateral"},
                {"name": "min_bars_between_trades", "type": "int", "default": 3, "min_value": 0, "max_value": 10, "step": 1, "description": "Cooldown entre trades para evitar sobre-operar"},
            ]
        )
    except ImportError:
        pass

    try:
        register_strategy_class(
            strategy_id="mean_reversion_bb_rsi",
            strategy_class=MeanReversionBBRSIStrategy,
            name="Mean Reversion BB+RSI",
            description="Estrategia de reversion a la media usando Bollinger Bands + RSI con filtro ADX. Opera cuando el precio toca las bandas extremas en mercados laterales (ADX bajo). Ideal para crypto futures.",
            parameters=[
                {"name": "bb_period", "type": "int", "default": 20, "min_value": 10, "max_value": 50, "step": 5, "description": "Periodo de las Bollinger Bands"},
                {"name": "bb_std", "type": "float", "default": 2.0, "min_value": 1.5, "max_value": 3.0, "step": 0.25, "description": "Desviaciones estandar para las bandas"},
                {"name": "rsi_period", "type": "int", "default": 14, "min_value": 7, "max_value": 28, "step": 1, "description": "Periodo del RSI"},
                {"name": "rsi_oversold", "type": "int", "default": 20, "min_value": 15, "max_value": 35, "step": 5, "description": "Nivel de sobreventa del RSI"},
                {"name": "rsi_overbought", "type": "int", "default": 80, "min_value": 65, "max_value": 85, "step": 5, "description": "Nivel de sobrecompra del RSI"},
                {"name": "adx_period", "type": "int", "default": 14, "min_value": 7, "max_value": 28, "step": 1, "description": "Periodo del ADX"},
                {"name": "adx_threshold", "type": "int", "default": 25, "min_value": 15, "max_value": 30, "step": 5, "description": "Umbral maximo de ADX para mercado lateral"},
                {"name": "atr_period", "type": "int", "default": 14, "min_value": 7, "max_value": 28, "step": 1, "description": "Periodo del ATR para stop loss/take profit"},
                {"name": "atr_sl_mult", "type": "float", "default": 1.5, "min_value": 0.5, "max_value": 3.0, "step": 0.25, "description": "Multiplicador ATR para stop loss"},
                {"name": "atr_tp_mult", "type": "float", "default": 2.0, "min_value": 1.0, "max_value": 4.0, "step": 0.25, "description": "Multiplicador ATR para take profit"},
                {"name": "min_bars_between_trades", "type": "int", "default": 3, "min_value": 0, "max_value": 10, "step": 1, "description": "Cooldown entre trades para evitar sobre-operar"},
            ]
        )
    except ImportError:
        pass

    try:
        register_strategy_class(
            strategy_id="trend_following_multi",
            strategy_class=TrendFollowingMultiStrategy,
            name="Trend Following Multi-Indicator",
            description="Estrategia de seguimiento de tendencia multi-indicador. Opera en mercados tendenciales (ADX > 25) usando EMA structure + Donchian breakout. Complementa MeanReversionBBRSI para cobertura completa de mercado.",
            parameters=[
                {"name": "ema_fast", "type": "int", "default": 10, "min_value": 5, "max_value": 15, "step": 1, "description": "Periodo de la EMA rapida para estructura de tendencia"},
                {"name": "ema_slow", "type": "int", "default": 30, "min_value": 20, "max_value": 50, "step": 5, "description": "Periodo de la EMA lenta para estructura de tendencia"},
                {"name": "donchian_entry_period", "type": "int", "default": 15, "min_value": 10, "max_value": 25, "step": 5, "description": "Periodo Donchian para deteccion de breakout de entrada"},
                {"name": "donchian_exit_period", "type": "int", "default": 10, "min_value": 5, "max_value": 15, "step": 1, "description": "Periodo Donchian para trailing stop de salida"},
                {"name": "max_lookback", "type": "int", "default": 28, "min_value": 20, "max_value": 40, "step": 4, "description": "Periodo N-day para confirmacion MAX/MIN"},
                {"name": "adx_period", "type": "int", "default": 14, "min_value": 10, "max_value": 20, "step": 2, "description": "Periodo del ADX"},
                {"name": "adx_entry_threshold", "type": "int", "default": 25, "min_value": 20, "max_value": 30, "step": 5, "description": "Umbral minimo ADX para entrada (mercado tendencial)"},
                {"name": "adx_strong_threshold", "type": "int", "default": 35, "min_value": 30, "max_value": 45, "step": 5, "description": "Umbral ADX para tendencia fuerte"},
                {"name": "max_distance_pct", "type": "float", "default": 5.0, "min_value": 3.0, "max_value": 8.0, "step": 0.5, "description": "Distancia maxima (%) del precio a EMA para evitar sobreextension"},
                {"name": "use_volume_filter", "type": "bool", "default": False, "description": "Activar filtro de confirmacion de volumen (OBV)"},
                {"name": "obv_period", "type": "int", "default": 20, "min_value": 10, "max_value": 30, "step": 5, "description": "Periodo para media movil del OBV"},
                {"name": "atr_period", "type": "int", "default": 14, "min_value": 10, "max_value": 20, "step": 2, "description": "Periodo del ATR para stop loss"},
                {"name": "atr_sl_mult", "type": "float", "default": 2.0, "min_value": 1.5, "max_value": 3.0, "step": 0.25, "description": "Multiplicador ATR para stop loss inicial"},
                {"name": "tp_ratio", "type": "float", "default": 2.0, "min_value": 1.5, "max_value": 3.0, "step": 0.25, "description": "R-multiple para take profit"},
                {"name": "use_trailing_stop", "type": "bool", "default": True, "description": "Activar trailing stop basado en Donchian"},
                {"name": "min_bars_between_trades", "type": "int", "default": 3, "min_value": 0, "max_value": 10, "step": 1, "description": "Cooldown entre trades para evitar sobre-operar"},
            ]
        )
    except ImportError:
        pass

    try:
        register_strategy_class(
            strategy_id="ml_trend_following",
            strategy_class=MLTrendFollowingStrategy,
            name="ML Trend Following (Min/Max Detection)",
            description="Estrategia basada en modelos Random Forest que detectan minimos y maximos locales. LONG cuando prob_minimo > umbral, SHORT cuando prob_maximo > umbral. Incluye gestion de riesgo con pausa por perdidas consecutivas y reactivacion tras wins en papel.",
            parameters=[
                {"name": "min_threshold", "type": "float", "default": 65.0, "min_value": 50.0, "max_value": 90.0, "step": 5.0, "description": "Umbral probabilidad minimo local (%)"},
                {"name": "max_threshold", "type": "float", "default": 65.0, "min_value": 50.0, "max_value": 90.0, "step": 5.0, "description": "Umbral probabilidad maximo local (%)"},
                {"name": "stop_loss_pct", "type": "float", "default": 3.0, "min_value": 1.0, "max_value": 10.0, "step": 0.5, "description": "Stop loss en porcentaje"},
                {"name": "take_profit_pct", "type": "float", "default": 5.0, "min_value": 2.0, "max_value": 15.0, "step": 1.0, "description": "Take profit en porcentaje"},
                {"name": "max_consecutive_losses", "type": "int", "default": 3, "min_value": 1, "max_value": 10, "step": 1, "description": "Perdidas consecutivas antes de pausar trading real"},
                {"name": "paper_wins_to_resume", "type": "int", "default": 2, "min_value": 1, "max_value": 5, "step": 1, "description": "Wins en papel necesarios para reactivar trading real"},
                {"name": "reduce_on_drawdown", "type": "bool", "default": True, "description": "Reducir tamano de posicion cuando drawdown > 10%"},
            ]
        )
    except ImportError:
        pass

    try:
        register_strategy_class(
            strategy_id="mlrsi_long",
            strategy_class=MLRSILongStrategy,
            name="MLRSI LONG",
            description="Estrategia LONG que combina RSI en sobreventa con indicadores ML de probabilidad (PMin/PMax). Entra cuando RSI sale de sobreventa y PMin cruza debajo del umbral. Sale cuando PMax cruza debajo del umbral tras estar arriba. Incluye salida de seguridad si PMin > umbral y precio < entrada.",
            parameters=[
                {"name": "rsi_period", "type": "int", "default": 14, "min_value": 7, "max_value": 21, "step": 1, "description": "Periodo del RSI"},
                {"name": "rsi_oversold", "type": "float", "default": 30.0, "min_value": 20.0, "max_value": 40.0, "step": 5.0, "description": "Nivel de sobreventa del RSI"},
                {"name": "rsi_overbought", "type": "float", "default": 70.0, "min_value": 60.0, "max_value": 80.0, "step": 5.0, "description": "Nivel de sobrecompra del RSI"},
                {"name": "pmin_threshold", "type": "float", "default": 75.0, "min_value": 50.0, "max_value": 90.0, "step": 5.0, "description": "Umbral de PMin en % (activacion y salida de seguridad)"},
                {"name": "pmax_threshold", "type": "float", "default": 75.0, "min_value": 50.0, "max_value": 90.0, "step": 5.0, "description": "Umbral de PMax en % (filtro de entrada y senal de salida)"},
                {"name": "stop_loss_pct", "type": "float", "default": 3.0, "min_value": 1.0, "max_value": 10.0, "step": 0.5, "description": "Stop loss en porcentaje"},
            ]
        )

        register_strategy_class(
            strategy_id="mlrsi_long_trailing_callback",
            strategy_class=MLRSILongTrailingCallbackStrategy,
            name="MLRSI LONG Trailing Callback",
            description="Estrategia LONG que combina RSI en sobreventa con PMin y filtro de MA. Usa take profit parcial (50% al 2%) y trailing stop con callback. Entrada: RSI sale de sobreventa + precio > MA 250. Salida: TP parcial + trailing stop 0.5%.",
            parameters=[
                {"name": "rsi_period", "type": "int", "default": 9, "min_value": 5, "max_value": 21, "step": 1, "description": "Periodo del RSI"},
                {"name": "rsi_oversold", "type": "float", "default": 30.0, "min_value": 15.0, "max_value": 40.0, "step": 5.0, "description": "Nivel de sobreventa del RSI"},
                {"name": "rsi_overbought", "type": "float", "default": 70.0, "min_value": 60.0, "max_value": 85.0, "step": 5.0, "description": "Nivel de sobrecompra del RSI"},
                {"name": "ma_period", "type": "int", "default": 250, "min_value": 50, "max_value": 500, "step": 25, "description": "Periodo de la media movil para filtro de tendencia"},
                {"name": "pmin_threshold", "type": "float", "default": 65.0, "min_value": 50.0, "max_value": 90.0, "step": 5.0, "description": "Umbral de PMin en % para activacion"},
                {"name": "stop_loss_pct", "type": "float", "default": 1.5, "min_value": 0.5, "max_value": 5.0, "step": 0.25, "description": "Stop loss en porcentaje"},
                {"name": "take_profit_pct", "type": "float", "default": 2.0, "min_value": 1.0, "max_value": 10.0, "step": 0.5, "description": "Porcentaje de ganancia para take profit parcial"},
                {"name": "partial_exit_pct", "type": "float", "default": 50.0, "min_value": 25.0, "max_value": 75.0, "step": 5.0, "description": "Porcentaje de la posicion a cerrar en TP parcial"},
                {"name": "callback_pct", "type": "float", "default": 0.5, "min_value": 0.25, "max_value": 3.0, "step": 0.25, "description": "Callback del trailing stop en porcentaje"},
            ]
        )

        register_strategy_class(
            strategy_id="mlrsi_short_trailing_callback",
            strategy_class=MLRSIShortTrailingCallbackStrategy,
            name="MLRSI SHORT Trailing Callback",
            description="Estrategia SHORT que combina RSI en sobrecompra con PMax y filtro de MA. Usa take profit parcial (50% al 2%) y trailing stop con callback. Entrada: RSI sale de sobrecompra + precio < MA 250. Salida: TP parcial + trailing stop 0.5%.",
            parameters=[
                {"name": "rsi_period", "type": "int", "default": 9, "min_value": 5, "max_value": 21, "step": 1, "description": "Periodo del RSI"},
                {"name": "rsi_oversold", "type": "float", "default": 30.0, "min_value": 15.0, "max_value": 40.0, "step": 5.0, "description": "Nivel de sobreventa del RSI"},
                {"name": "rsi_overbought", "type": "float", "default": 70.0, "min_value": 60.0, "max_value": 85.0, "step": 5.0, "description": "Nivel de sobrecompra del RSI"},
                {"name": "ma_period", "type": "int", "default": 250, "min_value": 50, "max_value": 500, "step": 25, "description": "Periodo de la media movil para filtro de tendencia"},
                {"name": "pmax_threshold", "type": "float", "default": 65.0, "min_value": 50.0, "max_value": 90.0, "step": 5.0, "description": "Umbral de PMax en % para activacion"},
                {"name": "stop_loss_pct", "type": "float", "default": 1.5, "min_value": 0.5, "max_value": 5.0, "step": 0.25, "description": "Stop loss en porcentaje"},
                {"name": "take_profit_pct", "type": "float", "default": 2.0, "min_value": 1.0, "max_value": 10.0, "step": 0.5, "description": "Porcentaje de ganancia para take profit parcial"},
                {"name": "partial_exit_pct", "type": "float", "default": 50.0, "min_value": 25.0, "max_value": 75.0, "step": 5.0, "description": "Porcentaje de la posicion a cerrar en TP parcial"},
                {"name": "callback_pct", "type": "float", "default": 0.5, "min_value": 0.25, "max_value": 3.0, "step": 0.25, "description": "Callback del trailing stop en porcentaje"},
            ]
        )

        register_strategy_class(
            strategy_id="rsi_long_parcialtrailing",
            strategy_class=RSILongParcialTrailingStrategy,
            name="RSI Long ParcialTrailing",
            description="Estrategia LONG basada en cruce de RSI sobre nivel de sobreventa, con cierre parcial y trailing stop.",
            parameters=[
                {"name": "rsi_period", "type": "int", "default": 14, "min_value": 5, "max_value": 21, "step": 1, "description": "Periodo del RSI"},
                {"name": "rsi_threshold", "type": "int", "default": 28, "min_value": 20, "max_value": 40, "step": 1, "description": "Nivel de sobreventa (cruce hacia arriba)"},
                {"name": "take_profit_pct", "type": "float", "default": 2.1, "min_value": 0.5, "max_value": 5.0, "step": 0.1, "description": "Ganancia para cierre parcial (%)"},
                {"name": "partial_exit_pct", "type": "float", "default": 50.0, "min_value": 20.0, "max_value": 80.0, "step": 5.0, "description": "Porcentaje de posicion a cerrar en TP"},
                {"name": "callback_pct", "type": "float", "default": 0.15, "min_value": 0.05, "max_value": 1.0, "step": 0.05, "description": "Callback del trailing stop (%)"},
                {"name": "stop_loss_pct", "type": "float", "default": 1.2, "min_value": 0.5, "max_value": 5.0, "step": 0.1, "description": "Stop loss fijo (%)"},
            ]
        )

        register_strategy_class(
            strategy_id="rsi_long_parcialtrailing_filtered",
            strategy_class=RSILongParcialTrailingFilteredStrategy,
            name="RSI Long ParcialTrailing Filtered",
            description="Estrategia LONG RSI con filtros de régimen y momentum. Optimizada con 6 años de datos BTC (2020-2026). Consistencia 83%, WR 72%, PF 1.62.",
            parameters=[
                {"name": "rsi_period", "type": "int", "default": 14, "min_value": 5, "max_value": 21, "step": 1, "description": "Periodo del RSI"},
                {"name": "rsi_threshold", "type": "int", "default": 32, "min_value": 25, "max_value": 40, "step": 1, "description": "Nivel de sobreventa (cruce hacia arriba)"},
                {"name": "take_profit_pct", "type": "float", "default": 1.6, "min_value": 0.5, "max_value": 5.0, "step": 0.1, "description": "Ganancia para cierre parcial (%)"},
                {"name": "partial_exit_pct", "type": "float", "default": 50.0, "min_value": 20.0, "max_value": 80.0, "step": 5.0, "description": "Porcentaje de posicion a cerrar en TP"},
                {"name": "callback_pct", "type": "float", "default": 0.05, "min_value": 0.01, "max_value": 1.0, "step": 0.01, "description": "Callback del trailing stop (%)"},
                {"name": "stop_loss_pct", "type": "float", "default": 1.8, "min_value": 0.5, "max_value": 5.0, "step": 0.1, "description": "Stop loss fijo (%)"},
                {"name": "skew_threshold", "type": "float", "default": -0.52, "min_value": -1.0, "max_value": 0.5, "step": 0.04, "description": "Umbral minimo de skewness de retornos"},
                {"name": "ichi_threshold", "type": "float", "default": -0.25, "min_value": -1.0, "max_value": 0.5, "step": 0.05, "description": "Umbral minimo de diferencia Ichimoku (%)"},
                {"name": "skew_period", "type": "int", "default": 20, "min_value": 10, "max_value": 50, "step": 5, "description": "Periodo para calculo de skewness"},
                {"name": "sma_period", "type": "int", "default": 200, "min_value": 100, "max_value": 300, "step": 50, "description": "Periodo SMA para deteccion de regimen"},
                {"name": "regime_slope_period", "type": "int", "default": 20, "min_value": 10, "max_value": 50, "step": 5, "description": "Periodo para pendiente de SMA"},
            ]
        )
    except ImportError:
        pass


def register_backtest_routes(app):
    """
    Registra las rutas de backtest y optimizacion en la app FastAPI.

    Llamar desde api.py:
        from strategytrader.backtest_api import register_backtest_routes
        register_backtest_routes(app)
    """

    job_manager = get_job_manager()

    # Registrar estrategias (funcion independiente para reusar desde CLI)
    _register_all_strategies()

    @app.get("/api/v1/strategies/available")
    async def list_available_strategies() -> List[StrategyDefinition]:
        """Lista todas las estrategias disponibles para backtest"""
        strategies = []
        for strategy_id, info in _available_strategies.items():
            strategies.append(StrategyDefinition(
                id=strategy_id,
                name=info["name"],
                description=info["description"],
                parameters=[StrategyParameter(**p) for p in info["parameters"]]
            ))
        return strategies

    @app.post("/api/v1/backtest/run")
    async def start_backtest(request: BacktestRequest) -> BacktestJobResponse:
        """
        Inicia un backtest asincrono.

        El backtest se ejecuta en segundo plano. Use GET /api/v1/backtest/{job_id}
        para consultar el progreso y resultados.
        """
        if not STRATEGY_AVAILABLE:
            raise HTTPException(status_code=503, detail="Strategy module not available")

        if request.strategy_id not in _available_strategies:
            raise HTTPException(
                status_code=400,
                detail=f"Strategy '{request.strategy_id}' not found. Available: {list(_available_strategies.keys())}"
            )

        # Crear job
        job_id = await job_manager.create_job(
            job_type=JobType.BACKTEST,
            params=request.model_dump(),
            executor=run_backtest,
            run_sync=True
        )

        return BacktestJobResponse(
            job_id=job_id,
            status="queued",
            message=f"Backtest job created. Use GET /api/v1/backtest/{job_id} to check status."
        )

    @app.get("/api/v1/backtest/{job_id}")
    async def get_backtest_status(job_id: str) -> JobStatusResponse:
        """Obtiene el estado y resultados de un backtest"""
        job = job_manager.get_job(job_id)

        if not job:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

        if job.type != JobType.BACKTEST:
            raise HTTPException(status_code=400, detail=f"Job {job_id} is not a backtest")

        job_dict = job.to_dict()

        return JobStatusResponse(
            job_id=job_dict["id"],
            type=job_dict["type"],
            status=job_dict["status"],
            progress=job_dict["progress"],
            result=job_dict["result"],
            created_at=job_dict["created_at"],
            started_at=job_dict["started_at"],
            completed_at=job_dict["completed_at"],
        )

    @app.post("/api/v1/backtest/{job_id}/cancel")
    async def cancel_backtest(job_id: str) -> Dict[str, Any]:
        """Cancela un backtest en ejecucion"""
        job = job_manager.get_job(job_id)

        if not job:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

        success = await job_manager.cancel_job(job_id)

        return {
            "job_id": job_id,
            "cancelled": success,
            "message": "Job cancelled" if success else "Job could not be cancelled (may have already completed)"
        }

    @app.get("/api/v1/backtest")
    async def list_backtests() -> List[JobStatusResponse]:
        """Lista todos los jobs de backtest"""
        jobs = job_manager.get_all_jobs(JobType.BACKTEST)

        return [
            JobStatusResponse(
                job_id=j.to_dict()["id"],
                type=j.to_dict()["type"],
                status=j.to_dict()["status"],
                progress=j.to_dict()["progress"],
                result=j.to_dict()["result"],
                created_at=j.to_dict()["created_at"],
                started_at=j.to_dict()["started_at"],
                completed_at=j.to_dict()["completed_at"],
            )
            for j in jobs[:20]  # Limitar a ultimos 20
        ]

    # ============ Endpoints de Optimizacion ============

    @app.post("/api/v1/optimize/run")
    async def start_optimization(request: OptimizationRequest) -> BacktestJobResponse:
        """
        Inicia una optimizacion asincrona.

        Metodos disponibles: grid, random, bayesian, genetic
        """
        if not OPTIMIZER_AVAILABLE:
            raise HTTPException(status_code=503, detail="Optimizer not available")

        if request.strategy_id not in _available_strategies:
            raise HTTPException(
                status_code=400,
                detail=f"Strategy '{request.strategy_id}' not found"
            )

        if request.method not in ["grid", "random", "bayesian", "genetic", "composite", "walk_forward"]:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid method '{request.method}'. Available: grid, random, bayesian, genetic, composite, walk_forward"
            )

        # Crear job
        job_id = await job_manager.create_job(
            job_type=JobType.OPTIMIZATION,
            params=request.model_dump(),
            executor=run_optimization,
            run_sync=True
        )

        return BacktestJobResponse(
            job_id=job_id,
            status="queued",
            message=f"Optimization job created. Use GET /api/v1/optimize/{job_id} to check status."
        )

    @app.get("/api/v1/optimize/{job_id}")
    async def get_optimization_status(job_id: str) -> JobStatusResponse:
        """Obtiene el estado y resultados de una optimizacion"""
        job = job_manager.get_job(job_id)

        if not job:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

        if job.type != JobType.OPTIMIZATION:
            raise HTTPException(status_code=400, detail=f"Job {job_id} is not an optimization")

        job_dict = job.to_dict()

        return JobStatusResponse(
            job_id=job_dict["id"],
            type=job_dict["type"],
            status=job_dict["status"],
            progress=job_dict["progress"],
            result=job_dict["result"],
            created_at=job_dict["created_at"],
            started_at=job_dict["started_at"],
            completed_at=job_dict["completed_at"],
        )

    @app.post("/api/v1/optimize/{job_id}/cancel")
    async def cancel_optimization(job_id: str) -> Dict[str, Any]:
        """Cancela una optimizacion en ejecucion"""
        job = job_manager.get_job(job_id)

        if not job:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

        success = await job_manager.cancel_job(job_id)

        return {
            "job_id": job_id,
            "cancelled": success,
        }

    @app.get("/api/v1/optimize")
    async def list_optimizations() -> List[JobStatusResponse]:
        """Lista todos los jobs de optimizacion"""
        jobs = job_manager.get_all_jobs(JobType.OPTIMIZATION)

        return [
            JobStatusResponse(
                job_id=j.to_dict()["id"],
                type=j.to_dict()["type"],
                status=j.to_dict()["status"],
                progress=j.to_dict()["progress"],
                result=j.to_dict()["result"],
                created_at=j.to_dict()["created_at"],
                started_at=j.to_dict()["started_at"],
                completed_at=j.to_dict()["completed_at"],
            )
            for j in jobs[:20]
        ]

    # ============ Endpoint de Jobs General ============

    @app.get("/api/v1/jobs")
    async def list_all_jobs() -> List[JobStatusResponse]:
        """Lista todos los jobs (backtests y optimizaciones)"""
        jobs = job_manager.get_all_jobs()

        return [
            JobStatusResponse(
                job_id=j.to_dict()["id"],
                type=j.to_dict()["type"],
                status=j.to_dict()["status"],
                progress=j.to_dict()["progress"],
                result=j.to_dict()["result"],
                created_at=j.to_dict()["created_at"],
                started_at=j.to_dict()["started_at"],
                completed_at=j.to_dict()["completed_at"],
            )
            for j in jobs[:50]
        ]

    # ============ Endpoints de Cache ============

    @app.get("/api/v1/cache/stats")
    async def get_cache_stats():
        """Obtiene estadísticas del cache de OHLCV"""
        cache = get_ohlcv_cache()
        return cache.stats()

    @app.post("/api/v1/cache/clear")
    async def clear_cache():
        """Limpia el cache de OHLCV"""
        cache = get_ohlcv_cache()
        cache.clear()
        return {"message": "Cache cleared", "stats": cache.stats()}

    return app
