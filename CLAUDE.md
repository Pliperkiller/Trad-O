# CLAUDE.md - Contexto del Proyecto Trad-O

## Instrucciones Generales

- **Idioma de comunicación:** Español
- **Idioma de documentación:** Inglés (solo cuando se solicite explícitamente)
- **No actualizar documentación** automáticamente - solo cuando el usuario lo pida
- **Priorizar modularización:** Si identificas código que debería modularizarse para mejorar su modificabilidad a largo plazo, hazlo
- **Rol:** Actúa como ingeniero de software senior full stack experto en trading cuantitativo, finanzas, patrones de diseño y buenas prácticas

---

## Descripción del Proyecto

**Trad-O** es un framework de trading algorítmico completo que permite:
- Crear y backtestear estrategias de inversión
- Optimizar parámetros de estrategias
- Ejecutar paper trading en tiempo real
- Gestionar riesgo y portfolios multi-activo
- Analizar rendimiento con 36+ métricas (incluyendo targets de mean reversion)
- Realizar stress testing (Monte Carlo, escenarios, sensibilidad)

---

## Estructura del Proyecto

```
Trad-O/
├── Trad-loop/              # Backend - Framework de trading (Python)
│   ├── DataExtractor/      # Extracción de datos de mercado (Clean Architecture)
│   ├── StrategyTrader/     # Motor de estrategias, backtesting, optimización
│   └── docs/               # Documentación técnica
│
├── MinMaxer/               # Módulo ML para detección de mínimos/máximos locales
│   ├── minmaxer/           # Paquete Python (detector, processor, downloader)
│   ├── model_*.joblib      # Modelos Random Forest entrenados
│   └── *.ipynb             # Notebooks de entrenamiento y validación
│
├── Optimus/                # Framework de optimización de estrategias
│   ├── optimus/            # Paquete Python principal
│   │   ├── data/           # Carga y descarga de datos OHLCV
│   │   ├── features/       # Feature engineering (100+ indicadores)
│   │   ├── analysis/       # Correlación, importancia, cuartiles
│   │   ├── filters/        # Simulación y combinación de filtros
│   │   ├── validation/     # Walk-forward, régimen, meta-optimización
│   │   ├── portfolio/      # Análisis multi-activo
│   │   └── visualization/  # Gráficos y reportes
│   ├── candlesticks/       # Datos OHLCV descargados
│   ├── records/            # Registros de trades
│   ├── notebooks/          # Notebooks de ejemplo
│   └── tests/              # Tests del framework
│
├── fyGraphr/               # Frontend - Visualización de gráficos (React/TypeScript)
│
├── cli/                    # CLI - Interfaz de línea de comandos
│   ├── commands/           # Comandos: strategy, optimizer, download, backtest, cache, info
│   ├── registry/           # Registros de estrategias y optimizadores
│   ├── formatters/         # Formatters Rich (tables, panels, progress)
│   └── tests/              # Tests del CLI
│
├── data_cache/             # Cache de datos OHLCV
├── pyproject.toml          # Entry point CLI: `trad`
├── start_trade.sh          # Script para iniciar ambos servicios
├── stop_trade.sh           # Script para detener servicios
└── CLAUDE.md               # Este archivo
```

---

## CLI: `trad`

### Stack Tecnológico
| Componente | Tecnología |
|-----------|-----------|
| Framework | Typer 0.9+ |
| Rendering | Rich 13+ |
| Testing | pytest + typer.testing.CliRunner |

### Estructura

```
cli/
├── __init__.py              # Version, setup de paths
├── __main__.py              # python -m cli
├── app.py                   # Typer app principal + registro de sub-apps
├── commands/
│   ├── strategy.py          # trad strategy list/[name]
│   ├── optimizer.py         # trad optimizer list/[name]
│   ├── download.py          # trad download [asset]
│   ├── backtest.py          # trad backtest run
│   ├── cache.py             # trad cache stats/clear/list
│   └── info.py              # trad info
├── registry/
│   ├── strategy_registry.py # Carga metadata desde backtest_api
│   └── optimizer_registry.py# Metadata estática de optimizadores
├── formatters/
│   ├── tables.py            # Rich tables para listas
│   ├── panels.py            # Rich panels para detalles
│   └── progress.py          # Rich progress para descargas
└── tests/
    ├── conftest.py          # Fixtures (CliRunner)
    ├── test_strategy_cmd.py
    ├── test_optimizer_cmd.py
    ├── test_download_cmd.py
    ├── test_registry.py
    └── test_formatters.py
```

### Comandos Disponibles

| Comando | Descripcion |
|---------|-------------|
| `trad --version` | Version del CLI |
| `trad strategy list` | Tabla con ID y nombre de las 12 estrategias |
| `trad strategy list --desc` | Tabla con ID, nombre y descripcion |
| `trad strategy [name] --desc` | Panel detallado: descripcion + tabla de parametros |
| `trad optimizer list` | Tabla con ID y nombre de los 6 optimizadores |
| `trad optimizer list --desc` | Tabla con ID, nombre y descripcion |
| `trad optimizer [name] --desc` | Panel detallado: descripcion + parametros + complejidad |
| `trad download [asset] --start --end --time` | Descarga OHLCV al directorio actual |
| `trad download [asset] --start --end --time --folder [path]` | Descarga a directorio especifico |
| `trad download [asset] --exchange [exchange]` | Elegir exchange (default: binance) |
| `trad backtest run --strategy [id] --data [csv]` | Backtest local sin FastAPI |
| `trad cache stats` | Estadisticas del cache OHLCV |
| `trad cache clear` | Limpiar cache |
| `trad cache list` | Listar archivos en cache |
| `trad info` | Resumen del framework (modulos, versiones) |

### Agregar un Nuevo Comando CLI

1. Crear archivo en `cli/commands/nuevo_comando.py`
2. Definir `app = typer.Typer()` con callbacks o commands
3. Registrar en `cli/app.py` con `app.add_typer(nuevo.app, name="nuevo")`
4. Agregar tests en `cli/tests/test_nuevo_cmd.py`
5. Actualizar esta sección de CLAUDE.md

### Instalación

```bash
pip install -e .   # Instala el entry point `trad`
trad --help        # Verificar instalacion
```

### Ejecutar Tests

```bash
pytest cli/tests/ -v
```

### Arquitectura Clave

- **Strategy Registry:** Importa metadata de `backtest_api._register_all_strategies()` (sin FastAPI)
- **Optimizer Registry:** Metadata estática enriquecida en `optimizer_registry.py`
- **Download:** Usa `OHLCVDownloader` de Optimus directamente
- **Backtest:** Usa clases de estrategia + `StrategyConfig` directamente

---

## Backend: Trad-loop

### Stack Tecnológico
| Componente | Tecnología |
|-----------|-----------|
| Lenguaje | Python 3.12 |
| API Framework | FastAPI 0.109.0 + Uvicorn 0.27.0 |
| Datos | pandas 2.2.0, numpy 1.26.4, scipy 1.12.0 |
| ML/Optimización | scikit-learn 1.7.2, scikit-optimize 0.10.2, joblib |
| Exchanges | ccxt (100+ exchanges), python-binance |
| Broker tradicional | ib_insync (Interactive Brokers) |
| Base de datos | SQLAlchemy 2.0.25, PostgreSQL (psycopg2) |
| WebSocket | websockets 15.0.1 |
| Testing | pytest 7.4.4, pytest-asyncio 0.23.3 |

### Módulos Principales

#### 1. DataExtractor (`Trad-loop/DataExtractor/`)
Extracción de datos de mercado con Clean Architecture:
```
src/
├── domain/          # Entidades: Candle, MarketConfig
├── application/     # Servicios y casos de uso
├── infrastructure/  # Adaptadores: Binance, Kraken, CCXT
└── presentation/    # GUI Tkinter, CLI
```

#### 2. StrategyTrader (`Trad-loop/StrategyTrader/strategytrader/`)

**Nota:** El código fuente está en `strategytrader/` (minúscula), no en `src/`.

| Módulo | Ubicación | Descripción |
|--------|-----------|-------------|
| **Strategy** | `strategy/` | Base abstracta `TradingStrategy`, signals, positions |
| **Indicators** | `indicators/` | 30+ indicadores técnicos + ML + APIs fundamentales |
| **ML Indicators** | `indicators/ml/` | Modelos Random Forest para detección min/max |
| **Optimizer** | `optimizer.py`, `optimizers/` | Grid, Random, Bayesian, Genetic, Walk-Forward (con paralelización) |
| **Paper Trading** | `paper_trading/` | Motor de simulación, 17+ tipos de órdenes |
| **Broker Bridge** | `broker_bridge/` | Capa unificada multi-broker (CCXT + IBKR) |
| **Portfolio** | `portfolio/` | Asset allocation, rebalanceo, métricas |
| **Risk Management** | `risk_management/` | Position sizing, límites, VaR, correlación |
| **Stress Testing** | `stress_testing/` | Monte Carlo, escenarios, sensibilidad |
| **Job Manager** | `job_manager.py` | Tareas asíncronas (backtest, optimización) |
| **Performance** | `performance/` | 36+ métricas de rendimiento (modularizado) |
| **API Modules** | `api_modules/` | StrategyRegistry, DataService (modularización) |
| **Cache OHLCV** | `api.py` | Sistema LRU con TTL para datos de mercado |

### Módulos Modularizados

#### performance/ - Análisis de Rendimiento
```
strategytrader/performance/
├── __init__.py              # Exporta PerformanceAnalyzer, PerformanceVisualizer
├── analyzer.py              # Clase principal PerformanceAnalyzer
├── visualizer.py            # Dashboards y gráficos (matplotlib/seaborn)
└── metrics/                 # Funciones de métricas por categoría
    ├── profitability.py     # Total return, CAGR, expectancy
    ├── risk.py              # Max drawdown, volatility, VaR, CVaR
    ├── risk_adjusted.py     # Sharpe, Sortino, Calmar, Omega
    ├── consistency.py       # Win rate, profit factor, R:R ratio
    ├── operational.py       # Trade counts, durations, streaks
    ├── mean_reversion.py    # MR-specific metrics, MRQS
    ├── trend_following.py   # TF-specific metrics, TFQS
    └── advanced.py          # SQN, UPI, MRTC, composite scores
```

El archivo `performance.py` mantiene compatibilidad hacia atrás re-exportando desde el paquete.

#### api/ - REST API (parcialmente modularizado)
```
strategytrader/api/
├── __init__.py              # FastAPI app y exportaciones
├── models.py                # Modelos Pydantic (Trade, Response, etc.)
├── services.py              # Strategy registry, CCXT cache
└── routes/                  # Handlers organizados por dominio
    ├── exchanges.py         # /api/v1/exchanges/*
    ├── ohlcv.py             # /api/v1/ohlcv
    ├── ml.py                # /api/v1/indicators/ml-*
    └── strategies.py        # /api/v1/strategies/*, /api/v1/trades/*
```

El archivo `api.py` principal sigue siendo funcional y es usado por `backtest_api.py`.

#### optimizer.py - Optimización (wrapper)
El archivo `optimizer.py` es un wrapper liviano que delega a los módulos en `optimizers/`:
- `optimizers/grid_search.py` - Búsqueda exhaustiva
- `optimizers/random_search.py` - Búsqueda aleatoria (paralelo)
- `optimizers/bayesian.py` - Optimización Bayesiana (paralelo)
- `optimizers/genetic.py` - Algoritmo genético
- `optimizers/walk_forward.py` - Walk-forward analysis
- `optimizers/composite.py` - Optimización en dos fases
- `optimizers/validation/` - Cross-validation, purged K-fold
- `optimizers/analysis/` - Stability, overfitting detection

### Estrategias Disponibles

| Estrategia | Archivo | Tipo | Descripción |
|-----------|---------|------|-------------|
| MA Crossover | `ma_crossover.py` | Simple | Cruce de medias móviles |
| Trend Following EMA | `trend_following_ema.py` | Trend | Sigue tendencia con EMA |
| Mean Reversion LR | `mean_reversion_lr.py` | Reversion | Regresión lineal bidireccional |
| Mean Reversion LR Long | `mean_reversion_lr_long.py` | Reversion | LONG only con regresión |
| Mean Reversion BB RSI | `mean_reversion_bb_rsi.py` | Reversion | Bollinger + RSI |
| Trend Following Multi | `trend_following_multi.py` | Multi-TF | Multi-timeframe |
| ML Trend Following | `ml_trend_following.py` | ML | Usa indicadores ML |
| MLRSI Long | `mlrsi_long.py` | ML | RSI oversold + probabilidad ML (PMin) |
| **MLRSI Long Trailing** | `mlrsi_long_trailingcallback.py` | ML | RSI oversold + PMin + Partial TP + Trailing Stop |
| **MLRSI Short Trailing** | `mlrsi_short_trailingcallback.py` | ML | RSI overbought + PMax + Partial TP + Trailing Stop |
| **RSI Long ParcialTrailing Filtered** | `rsi_long_parcialtrailing_filtered.py` | Filtered | RSI oversold + filtros régimen/momentum + Partial TP + Trailing Stop |

**Estrategia destacada - RSILongParcialTrailingFilteredStrategy:**
- **Entrada:** RSI cruza sobre umbral (32) + skewness > -0.52 + ichimoku diff > -0.25 + NO bear_weak
- **Salidas:**
  1. Partial take profit: Cierra 50% en ganancia del 1.6%
  2. Trailing stop: Trail posición restante con callback 0.05% desde highest
  3. Stop loss: Protección fija del 1.8%
- **Filtros:**
  - Return skewness > -0.52 (momentum)
  - Ichimoku Tenkan-Kijun diff > -0.25% (tendencia)
  - Régimen de mercado: evita bear_weak (precio < SMA200 AND SMA200 bajando)
- **Validación:** 6 años BTC/USDT 15m (2020-2026), 83.3% consistencia, 72.4% WR, PF 1.62, $7,112 PnL

**Estrategia destacada - MLRSILongTrailingCallbackStrategy:**
- **Entrada:** PMin > threshold AND RSI en oversold → entra al salir del oversold AND precio > MA
- **Salidas:**
  1. Partial take profit: Cierra 50% en ganancia del 2%
  2. Trailing stop: Trail posición restante con callback 0.5% desde highest
  3. Stop loss: Protección fija del 1.5%
- **Estado:** Usa `PositionState` para tracking de cierres parciales

**Estrategia análoga - MLRSIShortTrailingCallbackStrategy:**
- **Entrada:** PMax > threshold AND RSI en overbought → entra al salir del overbought AND precio < MA
- **Salidas:**
  1. Partial take profit: Cierra 50% en ganancia del 2%
  2. Trailing stop: Trail posición restante con callback 0.5% desde lowest
  3. Stop loss: Protección fija del 1.5%
- **Estado:** Usa `PositionState` para tracking de cierres parciales

### Crear una Nueva Estrategia

```python
# Trad-loop/StrategyTrader/strategytrader/strategy/strategies/mi_estrategia.py
from strategytrader.strategy.base import TradingStrategy, StrategyConfig
import pandas as pd

class MiEstrategia(TradingStrategy):
    def __init__(self, config: StrategyConfig, **params):
        super().__init__(config)
        self.param1 = params.get('param1', 14)

    def calculate_indicators(self):
        # Calcular indicadores sobre self.data
        self.data['ema'] = self.data['close'].ewm(span=self.param1).mean()

    def generate_signals(self) -> pd.Series:
        signals = pd.Series(index=self.data.index, data='HOLD')
        signals[self.data['close'] > self.data['ema']] = 'BUY'
        signals[self.data['close'] < self.data['ema']] = 'SELL'
        return signals
```

### APIs REST Principales

```
# Datos de mercado (api.py)
GET  /api/v1/exchanges                         # Exchanges disponibles
GET  /api/v1/exchanges/{exchange}/symbols      # Símbolos por exchange
GET  /api/v1/exchanges/{exchange}/info         # Info del exchange
GET  /api/v1/ohlcv                             # Datos OHLCV (query params)

# ML Indicators (api.py)
POST /api/v1/indicators/ml-probability         # Predicción ML min/max

# Estrategias y Backtest (backtest_api.py)
GET  /api/v1/strategies/available              # Estrategias con parámetros
POST /api/v1/backtest/run                      # Ejecutar backtest (async)
GET  /api/v1/backtest/{jobId}                  # Estado del backtest
POST /api/v1/backtest/{jobId}/cancel           # Cancelar backtest

# Optimización (backtest_api.py)
POST /api/v1/optimize/run                      # Ejecutar optimización (async)
GET  /api/v1/optimize/{jobId}                  # Estado de optimización
POST /api/v1/optimize/{jobId}/cancel           # Cancelar optimización

# Jobs y Cache (backtest_api.py)
GET  /api/v1/jobs                              # Lista de todos los jobs
GET  /api/v1/cache/stats                       # Estadísticas del caché OHLCV
POST /api/v1/cache/clear                       # Limpiar caché

# Paper Trading (paper_trading_api.py)
POST /api/v1/paper-trading/start               # Iniciar sesión
GET  /api/v1/paper-trading/sessions            # Sesiones activas
GET  /api/v1/paper-trading/session/{id}        # Estado de sesión
POST /api/v1/paper-trading/stop/{id}           # Detener sesión

# WebSocket (websocket_api.py)
WS   /ws/paper-trading/{sessionId}             # Updates de paper trading
WS   /ws/live-candles                          # Velas en tiempo real
```

### Patrones de Diseño Utilizados

| Patrón | Uso |
|--------|-----|
| **Strategy** | `TradingStrategy` como clase base abstracta |
| **Factory** | `PositionSizerFactory`, `RiskManagerFactory`, etc. |
| **Adapter** | `CCXTBroker`, `IBKRBroker` adaptan a `IBrokerAdapter` |
| **Observer** | `JobManager`, `RealtimeFeedManager` |
| **Repository** | `IMarketRepository` en DataExtractor |
| **DI** | Inyección de validadores y position sizers |
| **Template Method** | `backtest()` define flujo, subclases implementan detalles |

---

## Frontend: fyGraphr

### Stack Tecnológico
| Componente | Tecnología |
|-----------|-----------|
| Framework | React 19.2.0 |
| Lenguaje | TypeScript 5.9.3 |
| Build Tool | Vite 7.2.4 |
| Gráficos | lightweight-charts 5.1.0 |
| Estado | Zustand 5.0.9 |
| CSV Parser | PapaParse 5.5.3 |
| Testing | Vitest 4.0.17 |

### Estructura de Componentes

```
fyGraphr/src/
├── components/
│   ├── TradingChart/         # Contenedor principal del gráfico
│   ├── CandlestickChart/     # Gráfico de velas (lightweight-charts)
│   ├── Dashboard/            # Vista principal integrada
│   ├── Controls/             # Toolbar, modales de configuración
│   ├── IndicatorPanels/      # Paneles RSI, MACD, ADX, Stochastic, etc.
│   │   └── ProbabilityPanel/ # Panel de probabilidades ML (min/max)
│   ├── StrategyControl/      # Backtest, optimización, paper trading
│   ├── TradeNavigator/       # Navegación de trades
│   ├── Annotations/          # Herramientas de anotación en gráfico
│   └── ChartMenu/            # Menú contextual del gráfico
│
├── hooks/                    # Custom hooks de React
│   ├── useChartData.ts       # Gestión de datos OHLCV
│   ├── useIndicators.ts      # Cálculo de indicadores técnicos
│   ├── useMLIndicators.ts    # Cálculo de indicadores ML (probabilidades)
│   ├── useAnnotations.ts     # Gestión de anotaciones
│   ├── useBacktestIndicators.ts # Indicadores para backtest
│   └── usePersistence.ts     # Auto-guardado en localStorage
│
├── services/
│   ├── csvParser.ts          # Parser de CSV
│   ├── indicatorCalculator.ts # Cálculo de 20+ indicadores técnicos
│   ├── mlIndicators.ts       # Cálculo de indicadores ML
│   └── persistenceService.ts # Servicio de persistencia
│
├── integrations/tradloop/    # Conexión con backend
│   ├── apiClient.ts          # Cliente HTTP centralizado
│   ├── useBacktest.ts        # Hook para backtests
│   ├── useOptimization.ts    # Hook para optimización
│   ├── usePaperTrading.ts    # Hook para paper trading (WebSocket)
│   ├── useLiveCandles.ts     # WebSocket para velas en vivo
│   ├── useOHLCV.ts           # Hook para obtener OHLCV
│   ├── useExchanges.ts       # Hook para listar exchanges
│   ├── useTrades.ts          # Hook para obtener trades
│   ├── TradeOverlay.tsx      # Overlay de trades en gráfico
│   └── types.ts              # Tipos de integración
│
├── utils/
│   └── strategyIndicatorMapper.ts # Mapeo estrategia-indicadores
│
└── types/                    # Definiciones TypeScript
    ├── ohlcv.ts
    ├── indicators.ts
    ├── annotations.ts
    └── config.ts
```

### Indicadores Soportados (30+)

**Trend (Overlay):** EMA, SMA, VWMA, Parabolic SAR, Supertrend, Ichimoku, Pivot Points

**Momentum (Panel):** RSI, MACD, Stochastic, Williams %R, ADX

**Volatility (Overlay):** Bollinger Bands, Keltner Channels, Donchian, ATR

**Volume (Panel):** OBV, CMF, MFI, VWAP

**ML Indicators (Panel):**
- `min_max_probability` - Probabilidad de mínimo/máximo local (Random Forest)
  - Modelos entrenados: `model_min_normalized.joblib`, `model_max_normalized.joblib`
  - Features normalizadas para escala-invariancia
  - Integrado en estrategias MLRSI*

**Fundamental (Backend):** CoinGecko, Santiment, DefiLlama, Alternative.me (Fear&Greed), Glassnode

---

## MinMaxer: Módulo de Detección ML

Módulo independiente para detectar mínimos y máximos locales en series de precios usando Random Forest.

### Estructura
```
MinMaxer/
├── minmaxer/
│   ├── binance_downloader.py      # Descarga datos de Binance
│   ├── detector.py                # Lógica de detección min/max
│   ├── processor.py               # Procesamiento de datos
│   ├── symbols_glossary.py        # Gestión de símbolos
│   ├── downloader.py              # Descargador genérico
│   └── incremental_downloader.py  # Descarga incremental
├── train_models.py                # Script de entrenamiento
├── model_min_normalized.joblib    # Modelo para mínimos (5.7MB)
├── model_max_normalized.joblib    # Modelo para máximos (5.6MB)
├── model_config.joblib            # Configuración de normalización
└── *.ipynb                        # Notebooks de análisis
```

### Integración con StrategyTrader
Los modelos entrenados se copian a `strategytrader/indicators/ml/models/` y se usan via:
```python
from strategytrader.indicators.ml.probability import min_max_probability

result = min_max_probability(df)
# result.prob_minimo: array de probabilidades de mínimo local
# result.prob_maximo: array de probabilidades de máximo local
```

### Reentrenar Modelos
```bash
cd MinMaxer
python train_models.py
# Copiar nuevos .joblib a strategytrader/indicators/ml/models/
```

---

## Cómo Ejecutar el Proyecto

### Iniciar servicios
```bash
./start_trade.sh
```
- **Backend:** http://localhost:8000
- **Frontend:** http://localhost:5173
- **Logs:** `/tmp/tradloop.log`, `/tmp/fygraphr.log`

### Detener servicios
```bash
./stop_trade.sh
```

### Ejecutar tests (backend)
```bash
cd Trad-loop/StrategyTrader
pytest tests/ -v
```

### Desarrollo frontend
```bash
cd fyGraphr
npm run dev    # Servidor de desarrollo
npm run build  # Build de producción
npm run lint   # Validación ESLint
```

### CLI
```bash
pip install -e .       # Instalar CLI
trad --help            # Ver comandos disponibles
pytest cli/tests/ -v   # Tests del CLI
```

---

## Flujos de Desarrollo Comunes

### Agregar un nuevo indicador técnico

1. **Backend:** `Trad-loop/StrategyTrader/strategytrader/indicators/technical/`
   - Crear archivo o agregar función al módulo correspondiente
   - Seguir el patrón de los indicadores existentes (retornar NamedTuple o dataclass)

2. **Frontend:** `fyGraphr/src/services/indicatorCalculator.ts`
   - Agregar función de cálculo
   - Actualizar tipos en `src/types/indicators.ts`

### Agregar un indicador ML

1. **Backend:** `Trad-loop/StrategyTrader/strategytrader/indicators/ml/`
   - Crear archivo con función de cálculo
   - Los modelos van en `indicators/ml/models/`
   - Exponer via endpoint en `api.py` si se necesita desde frontend

2. **Frontend:** `fyGraphr/src/services/mlIndicators.ts`
   - Agregar función que llame al endpoint del backend
   - Crear hook en `hooks/useMLIndicators.ts`

### Agregar un nuevo endpoint API

1. Ubicación: `Trad-loop/StrategyTrader/strategytrader/api.py` o crear módulo en `api_modules/`
2. Seguir patrón FastAPI existente
3. Si es async de larga duración, usar `JobManager`

### Conectar nuevo broker

1. Crear adaptador en `Trad-loop/StrategyTrader/strategytrader/broker_bridge/adapters/`
2. Implementar interfaz `IBrokerAdapter` (en `core/interfaces.py`)
3. Registrar en `UnifiedExecutor` (en `execution/unified_executor.py`)

### Agregar tipo de orden

1. Ubicación: `Trad-loop/StrategyTrader/strategytrader/paper_trading/orders/`
2. Heredar de `BaseOrder` (en `orders/base.py`) o usar patrón existente
3. Registrar en `OrderSimulator` o en el simulador especializado correspondiente

### Modificar o agregar parámetros a una estrategia

Cuando se modifican los parámetros de una estrategia (agregar, eliminar, o cambiar defaults/rangos), **SIEMPRE** actualizar estos archivos en orden:

1. **Clase de estrategia:** `Trad-loop/StrategyTrader/strategytrader/strategy/strategies/<estrategia>.py`
   - Agregar parámetro al `__init__` con tipo y default
   - Agregar al docstring
   - Implementar lógica que use el parámetro

2. **Registro en API:** `Trad-loop/StrategyTrader/strategytrader/backtest_api.py`
   - Buscar `register_strategy_class` de la estrategia modificada
   - Agregar/actualizar el parámetro en la lista `parameters`:
     ```python
     {
         "name": "param_name",
         "type": "int",  # int, float, bool, str
         "default": 5,
         "min_value": 1,
         "max_value": 20,
         "step": 1,
         "description": "Descripción del parámetro"
     }
     ```

3. **Frontend:** El frontend carga los parámetros dinámicamente desde `/api/v1/strategies/available`, por lo que **NO requiere cambios** para nuevos parámetros. Solo verificar que aparezcan correctamente.

**Nota:** Los parámetros registrados en `backtest_api.py` se usan tanto para backtest como para optimización. El frontend permite configurar rangos de optimización basándose en `min_value`, `max_value` y `step`.

### Agregar una nueva métrica de optimización

Cuando se crea una nueva métrica que puede usarse como objetivo de optimización, **SIEMPRE** actualizar estos archivos:

1. **Performance Metrics:** `Trad-loop/StrategyTrader/strategytrader/performance/metrics/`
   - Crear nueva función en el archivo de categoría apropiado (ej: `advanced.py` para métricas compuestas)
   - Exportar desde `metrics/__init__.py`
   - Llamar la función en `analyzer.py` dentro de `calculate_all_metrics()`
   - Agregar al `print_report()` si es relevante

2. **Base de estrategia:** `Trad-loop/StrategyTrader/strategytrader/strategy/base.py`
   - Agregar el cálculo en `get_performance_metrics()` (usado por el optimizador)
   - **IMPORTANTE:** También agregar al diccionario de retorno cuando `not self.closed_trades` (línea ~406) para evitar que el optimizador reciba `-inf`

3. **Frontend:** `fyGraphr/src/integrations/tradloop/useOptimization.ts`
   - Agregar a la constante `OBJECTIVE_METRICS`:
     ```typescript
     { value: 'metric_name', label: 'Nombre Visible', description: 'Descripción' },
     ```

**Importante:** El optimizador usa `metrics.get(objective_metric, -np.inf)`. Si la métrica no existe en el diccionario retornado por `get_performance_metrics()`, el resultado será `-10000000000` (aproximadamente `-inf`). Por eso es crítico:
- Agregar la métrica al retorno de `get_performance_metrics()` en `base.py`
- Agregar un valor por defecto (típicamente 0.0) en el caso de 0 trades

### Paralelización de Optimizadores

Los optimizadores Bayesian y Random Search soportan ejecución paralela mediante `ProcessPoolExecutor`. Para habilitar:

```python
optimizer.random_search(n_iter=100, n_jobs=4)  # 4 workers paralelos
optimizer.bayesian_optimization(n_calls=50, n_jobs=4)
```

**Arquitectura de paralelización:**
- Las funciones `_evaluate_params_worker` están definidas a nivel de módulo (no como métodos de clase) para ser serializables por pickle
- Cada worker recibe: `strategy_class`, `config_template`, `data`, `objective_metric`, `params_dict`
- El config se convierte a `StrategyConfig` si viene como dict para compatibilidad

**Archivos clave:**
- `strategytrader/optimizers/bayesian.py`: `_evaluate_params_worker()` para optimización Bayesiana
- `strategytrader/optimizers/random_search.py`: `_evaluate_params_worker()` para búsqueda aleatoria

---

## Archivos Clave por Funcionalidad

| Funcionalidad | Archivo Backend | Archivo Frontend |
|---------------|-----------------|------------------|
| Estrategias | `strategytrader/strategy/base.py` | - |
| Nuevas Estrategias | `strategytrader/strategy/strategies/*.py` | - |
| Backtest | `strategytrader/backtest_api.py` | `integrations/tradloop/useBacktest.ts` |
| Indicadores Técnicos | `strategytrader/indicators/technical/*.py` | `services/indicatorCalculator.ts` |
| Indicadores ML | `strategytrader/indicators/ml/probability.py` | `services/mlIndicators.ts`, `hooks/useMLIndicators.ts` |
| Optimización | `strategytrader/optimizer.py`, `optimizers/*.py` | `integrations/tradloop/useOptimization.ts` |
| Paralelización | `strategytrader/optimizers/{bayesian,random_search}.py` | - |
| Paper Trading | `strategytrader/paper_trading/engine.py` | `integrations/tradloop/usePaperTrading.ts` |
| Órdenes | `strategytrader/paper_trading/orders/*.py` | - |
| Risk Mgmt | `strategytrader/risk_management/risk_manager.py` | - |
| Portfolio | `strategytrader/portfolio/portfolio_manager.py` | - |
| Stress Testing | `strategytrader/stress_testing/stress_tester.py` | - |
| Broker Bridge | `strategytrader/broker_bridge/adapters/*.py` | - |
| Performance | `strategytrader/performance/analyzer.py` | - |
| Cache OHLCV | `strategytrader/api.py` (OHLCVCache class) | - |
| Gráficos | - | `components/CandlestickChart/` |
| WebSocket | `strategytrader/websocket_api.py` | `integrations/tradloop/useLiveCandles.ts` |
| CLI | `cli/app.py`, `cli/commands/*.py` | - |

---

## Optimus: Framework de Optimización de Estrategias

### Descripción

**Optimus** es un framework modularizado para el proceso completo de optimización de estrategias de trading. Permite análisis estadístico, feature engineering, diseño de filtros y validación walk-forward.

### Estructura

```
Optimus/
├── optimus/                # Paquete Python principal
│   ├── data/               # Carga y descarga de datos
│   │   ├── loader.py       # load_candles(), load_trades()
│   │   └── downloader.py   # OHLCVDownloader (ccxt)
│   │
│   ├── features/           # Feature Engineering
│   │   ├── calculator.py   # add_all_features()
│   │   └── categories/     # Indicadores por categoría
│   │       ├── momentum.py     # RSI, Stochastic, MACD, ADX
│   │       ├── volume.py       # OBV, MFI, CMF, VWAP
│   │       ├── trend.py        # EMAs, Ichimoku, Supertrend
│   │       ├── volatility.py   # ATR, Bollinger, Keltner
│   │       └── statistical.py  # Skewness, régimen, Hurst
│   │
│   ├── analysis/           # Análisis Estadístico
│   │   ├── trade_mapper.py     # map_trades_to_features()
│   │   ├── correlation.py      # calculate_correlations()
│   │   ├── feature_importance.py # Random Forest importance
│   │   └── quartile_analysis.py  # analyze_by_quartiles()
│   │
│   ├── filters/            # Diseño de Filtros
│   │   ├── simulator.py    # simulate_filter()
│   │   ├── combinator.py   # generate_filter_combinations()
│   │   └── optimizer.py    # grid_search_thresholds()
│   │
│   ├── validation/         # Validación
│   │   ├── walk_forward.py     # walk_forward_validation()
│   │   ├── regime_analysis.py  # classify_regime(), analyze_by_regime()
│   │   └── meta_optimizer.py   # meta_optimize_windows()
│   │
│   ├── portfolio/          # Multi-Activo
│   │   └── diversification.py  # analyze_correlation_oos()
│   │
│   └── visualization/      # Visualización
│       ├── diagnostic.py   # plot_diagnostic_dashboard()
│       ├── heatmaps.py     # plot_parameter_heatmap()
│       ├── reports.py      # generate_optimization_report()
│       └── utils.py        # smart_sample(), aggregate_data()
│
├── candlesticks/           # Datos OHLCV descargados
├── records/                # Registros de trades (CSV)
├── notebooks/              # Notebooks de ejemplo
└── tests/                  # Tests unitarios
```

### Uso Básico

```python
from optimus.data import load_candles, load_trades
from optimus.features import add_all_features
from optimus.analysis import map_trades_to_features, calculate_correlations
from optimus.filters import simulate_filter, generate_filter_combinations
from optimus.validation import walk_forward_validation

# 1. Cargar datos
df_candles = load_candles('candlesticks/BTC_USDT_15m.csv')
df_trades = load_trades('records/trades.csv')

# 2. Calcular 100+ indicadores
df_candles = add_all_features(df_candles)

# 3. Mapear trades a features
df_analysis = map_trades_to_features(df_trades, df_candles)

# 4. Analizar correlaciones
df_corr = calculate_correlations(df_analysis, target_col='is_winner')

# 5. Simular filtros
result = simulate_filter(df_analysis, "RSI < 35", df_analysis['rsi_14'] < 35)

# 6. Validación Walk-Forward
wf_result = walk_forward_validation(df_candles, MyStrategy, params)
```

### Features Calculadas (~100)

| Categoría | Indicadores |
|-----------|-------------|
| **Momentum** | RSI (7,14,21), Stochastic, Williams %R, ROC, CCI, MACD, ADX |
| **Volume** | Volume ratio, OBV, MFI, CMF, ADL, VWAP, VPT, Force Index |
| **Trend** | EMA/SMA deviations, Ichimoku, Supertrend, PSAR, Aroon, TRIX |
| **Volatility** | ATR%, Bollinger position/width, Keltner, Donchian, Ulcer Index |
| **Statistical** | Skewness, Kurtosis, Z-score, Hurst, régimen, gaps, efficiency |

### Integración con StrategyTrader

Optimus usa las clases de StrategyTrader para backtesting:

```python
import sys
sys.path.insert(0, '/home/denryoku/code/Trad-O/Trad-loop/StrategyTrader')

from strategytrader.strategy.strategies.rsi_long_parcialtrailing_filtered import (
    RSILongParcialTrailingFilteredStrategy
)

# Walk-forward usa la estrategia directamente
wf_result = walk_forward_validation(
    df_candles,
    RSILongParcialTrailingFilteredStrategy,
    strategy_params={},
    is_years=2.0,
    oos_months=6
)
```

### Ejecutar Tests

```bash
cd Optimus
python -m pytest tests/ -v
```

---

## Convenciones de Código

### Backend (Python)
- Type hints en todas las funciones públicas
- Dataclasses para estructuras de datos
- Docstrings en inglés (solo cuando se solicite documentar)
- Tests con pytest en `tests/`
- Formateo con Black, linting con Flake8

### Frontend (TypeScript)
- Interfaces para props y tipos
- Custom hooks para lógica reutilizable
- CSS Modules para estilos
- Componentes funcionales con hooks

---

## Notas Importantes

1. **No crear documentación** (READMEs, docstrings) a menos que se solicite explícitamente
2. **Modularizar proactivamente** cuando el código lo requiera
3. **Mantener consistencia** con patrones existentes
4. **Tests son importantes** - ejecutar antes de confirmar cambios significativos
5. **El proyecto soporta múltiples exchanges** - considerar compatibilidad al hacer cambios
6. **Eliminar scripts auxiliares** - Después de usar scripts auxiliares (generadores de PDF, análisis de correlación, visualizaciones temporales, etc.), **SIEMPRE eliminarlos**. Solo deben quedar en el repositorio los archivos de producción y los resultados generados (PDFs, gráficos, etc.)

### ⚠️ IMPORTANTE: Actualizar CLAUDE.md

**Después de cada cambio o ajuste mayor**, SIEMPRE actualizar este archivo CLAUDE.md. Esto incluye:
- Agregar nuevas estrategias
- Crear nuevos módulos o paquetes
- Agregar nuevos endpoints API
- Modificar la estructura de directorios
- Agregar nuevas métricas de optimización
- Cambios significativos en arquitectura
- Nuevas integraciones (brokers, exchanges, APIs)
- Cambios en flujos de desarrollo

La documentación actualizada es crítica para mantener el contexto del proyecto y facilitar el desarrollo futuro.

---

## Planes de Expansión

### 1. Strategy Discovery: Mapeo de Señales a Indicadores

**Objetivo:** Dado un conjunto de señales de compra/venta (manuales o externas), descubrir automáticamente qué combinación de indicadores técnicos las genera mejor. Ingeniería inversa de estrategias.

**Casos de Uso:**
- Analista marca manualmente entradas/salidas óptimas → sistema genera estrategia replicable
- Importar señales de otro sistema → extraer la lógica subyacente
- Validar intuición de trading con reglas cuantificables

**Aproximaciones Técnicas:**

#### 1.1 Clasificación Supervisada (Feature Engineering)
```python
# Calcular 50+ indicadores como features
features = {
    'rsi_14', 'rsi_7', 'macd_hist', 'bb_position',
    'adx', 'stoch_k', 'ema_cross', 'volume_sma_ratio', ...
}
# Entrenar RandomForest/XGBoost para predecir señales
# Extraer feature importance → indicadores más relevantes
```

#### 1.2 Decision Tree Rule Extraction
```python
# Entrenar árbol de decisión interpretable
tree = DecisionTreeClassifier(max_depth=5)
# Extraer reglas legibles:
# IF rsi_14 <= 30 AND macd_hist > 0 AND close > sma_200 THEN BUY
```

#### 1.3 Genetic Programming (Evolución de Reglas)
```python
# Evolucionar expresiones booleanas que maximicen F1-score
# con las señales objetivo
# Resultado: Regla ejecutable como estrategia
```

#### 1.4 Symbolic Regression
```python
# Encontrar fórmula matemática que ajuste las señales
# signal = sign(RSI - 30) * sign(MACD) * (close > SMA_50)
```

**Arquitectura Propuesta:**

```
Trad-loop/StrategyTrader/src/
├── strategy_discovery/
│   ├── __init__.py
│   ├── feature_calculator.py    # Calcula 50+ indicadores
│   ├── signal_analyzer.py       # Correlación señales-indicadores
│   ├── rule_extractor.py        # Decision Tree → reglas
│   ├── genetic_strategy.py      # GP para evolucionar estrategias
│   └── strategy_generator.py    # Genera código Python ejecutable
```

**API Endpoints:**
```
POST /api/v1/strategy-discovery/analyze
  Input: { ohlcv_data, signals: [{timestamp, type: 'entry'|'exit'}] }
  Output: { feature_importance, correlations, suggested_rules }

POST /api/v1/strategy-discovery/generate
  Input: { ohlcv_data, signals, method: 'decision_tree'|'genetic'|'regression' }
  Output: { strategy_code, accuracy, f1_score, rules_explanation }
```

**Frontend (fyGraphr):**
- Herramienta para marcar señales manualmente en el gráfico ✅ (ya implementado con entry/exit markers)
- Exportar señales a CSV ✅ (ya implementado)
- Panel de "Strategy Discovery" para ejecutar análisis
- Visualización de reglas descubiertas
- Botón "Generar Estrategia" → crea archivo .py listo para backtest

**Dependencias Adicionales:**
```
scikit-learn    # Clasificación, árboles de decisión
gplearn         # Genetic Programming (opcional)
pysr            # Symbolic Regression (opcional)
shap            # Explicabilidad de features
```

**Prioridad:** Media-Alta
**Complejidad:** Alta
**Dependencias:** Ninguna (módulo independiente)

---

### 2. Live Trading Bot: Ejecución Real mediante API

**Objetivo:** Ejecutar estrategias en tiempo real contra exchanges reales (no solo paper trading), con gestión de riesgo, monitoreo y alertas.

**Casos de Uso:**
- Ejecutar estrategia validada en backtest contra Binance/Kraken en vivo
- Bot 24/7 con monitoreo y alertas (Telegram, Discord, email)
- Múltiples estrategias corriendo en paralelo
- Kill switch y circuit breakers automáticos

**Componentes del Sistema:**

#### 2.1 Trading Engine (Core)
```python
# Motor principal que ejecuta estrategias en vivo
class LiveTradingEngine:
    def __init__(self, strategy, broker, risk_manager):
        self.strategy = strategy
        self.broker = broker  # CCXTBroker o IBKRBroker
        self.risk_manager = risk_manager
        self.is_running = False

    async def run(self):
        """Loop principal del bot"""
        while self.is_running:
            candle = await self.broker.get_latest_candle()
            signal = self.strategy.evaluate(candle)

            if signal and self.risk_manager.approve(signal):
                order = await self.broker.execute(signal)
                await self.notify(order)
```

#### 2.2 Risk Management en Vivo
- **Position limits:** Máximo % del portfolio por posición
- **Daily loss limit:** Detener trading si pérdida diaria > X%
- **Drawdown protection:** Reducir tamaño si drawdown > umbral
- **Correlation limits:** No abrir posiciones correlacionadas
- **Circuit breakers:** Pausar ante volatilidad extrema o errores de API

#### 2.3 Order Management
- **Order types:** Market, Limit, Stop-Loss, Take-Profit, Trailing Stop, OCO
- **Smart execution:** Dividir órdenes grandes (iceberg)
- **Retry logic:** Reintentos con backoff exponencial
- **Reconciliation:** Verificar estado de órdenes periódicamente

#### 2.4 Monitoring & Alertas
```python
# Sistema de notificaciones
class AlertManager:
    channels = ['telegram', 'discord', 'email', 'webhook']

    events = [
        'order_filled',
        'position_opened',
        'position_closed',
        'stop_loss_triggered',
        'daily_summary',
        'error_critical',
        'risk_limit_reached'
    ]
```

**Arquitectura Propuesta:**

```
Trad-loop/StrategyTrader/src/
├── live_trading/
│   ├── __init__.py
│   ├── engine.py              # LiveTradingEngine principal
│   ├── order_manager.py       # Gestión y tracking de órdenes
│   ├── position_tracker.py    # Estado de posiciones en tiempo real
│   ├── risk_guardian.py       # Risk management en vivo
│   ├── circuit_breaker.py     # Kill switches y protecciones
│   ├── reconciler.py          # Sincronización con exchange
│   └── alerts/
│       ├── __init__.py
│       ├── telegram.py
│       ├── discord.py
│       └── email.py
```

**API Endpoints:**
```
POST /api/v1/live/start
  Input: { strategy_id, symbol, exchange, config, risk_params }
  Output: { session_id, status }

POST /api/v1/live/stop/{session_id}
DELETE /api/v1/live/emergency-stop  # Kill switch global

GET  /api/v1/live/sessions          # Sesiones activas
GET  /api/v1/live/session/{id}      # Estado detallado
GET  /api/v1/live/positions         # Posiciones abiertas
GET  /api/v1/live/orders            # Órdenes pendientes
GET  /api/v1/live/pnl               # P&L en tiempo real

WS   /ws/live/{session_id}          # Stream de eventos en vivo
```

**Frontend (fyGraphr):**
- Panel "Live Trading" con sesiones activas
- Visualización de posiciones y P&L en tiempo real
- Botones de control: Start, Stop, Emergency Stop
- Log de eventos y órdenes ejecutadas
- Configuración de alertas

**Consideraciones de Seguridad:**
- API keys encriptadas en reposo (nunca en código)
- Permisos mínimos en exchange (solo trading, no withdrawal)
- Rate limiting para evitar bans
- Logging exhaustivo para auditoría
- Modo "dry-run" para validar antes de ir live

**Dependencias Adicionales:**
```
python-telegram-bot  # Alertas Telegram
discord.py           # Alertas Discord
aiosmtplib           # Email async
cryptography         # Encriptación de API keys
redis                # Cache de estado (opcional)
```

**Prioridad:** Alta
**Complejidad:** Muy Alta
**Dependencias:** broker_bridge (ya existe), paper_trading (referencia)

---

### 3. Futuros Planes Adicionales

| Plan | Descripción | Estado |
|------|-------------|--------|
| **Multi-Timeframe** | Estrategias que combinan señales de múltiples timeframes | ✅ Implementado (trend_following_multi.py) |
| **ML Strategies** | Estrategias basadas en modelos de ML | ✅ Parcial (Random Forest via MinMaxer) |
| **Deep Learning** | LSTM, Transformers para predicción | Pendiente (Media) |
| **Portfolio Rebalancing Bot** | Rebalanceo automático de portfolios | Pendiente (Media) |
| **Sentiment Analysis** | Integrar datos de sentimiento (Twitter, news, Fear&Greed) | Pendiente (Baja) |
| **Options Support** | Soporte para estrategias de opciones (Greeks, spreads) | Pendiente (Baja) |
| **Backtesting Distribuido** | Ejecutar backtests en cluster para optimización masiva | Pendiente (Baja) |
