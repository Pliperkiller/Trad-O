# Trad-O

**Full-Stack Algorithmic Trading Framework with ML Integration**

A comprehensive trading ecosystem combining backtesting, optimization, paper trading, ML-based indicators, and real-time charting in a unified platform.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![React](https://img.shields.io/badge/React-19.2-61DAFB?logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-0.109-009688?logo=fastapi&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?logo=typescript&logoColor=white)

---

## Overview

Trad-O is a monorepo containing five integrated modules for quantitative trading:

| Module | Description |
|--------|-------------|
| **Trad-loop** | Core trading engine with REST/WebSocket APIs |
| **fyGraphr** | React dashboard for real-time visualization |
| **MinMaxer** | ML models for market turning point detection |
| **Optimus** | Advanced strategy optimization framework |
| **CLI** | Command-line interface for all operations |

---

## Architecture

```
Trad-O/
├── Trad-loop/              # Backend trading engine
│   └── StrategyTrader/
│       ├── src/
│       │   ├── strategy/       # 12 trading strategies
│       │   ├── indicators/     # 30+ technical indicators
│       │   ├── optimizers/     # Optimization algorithms
│       │   ├── paper_trading/  # Order simulation
│       │   ├── broker_bridge/  # Multi-broker execution
│       │   └── api.py          # FastAPI endpoints
│       └── tests/
│
├── fyGraphr/               # Frontend dashboard
│   ├── src/
│   │   ├── components/     # TradingChart, CandlestickChart, IndicatorPanels
│   │   ├── hooks/          # useChartData, useIndicators, useMLIndicators
│   │   └── store/          # Zustand state management
│   └── vite.config.ts
│
├── MinMaxer/               # ML module
│   ├── models/             # Pre-trained Random Forest models
│   │   ├── model_min_normalized.joblib
│   │   └── model_max_normalized.joblib
│   └── notebooks/          # Training & validation
│
├── Optimus/                # Optimization framework
│   ├── data/               # OHLCV loading & downloading
│   ├── features/           # 100+ feature indicators
│   ├── analysis/           # Correlation, feature importance
│   ├── filters/            # Filter design & optimization
│   ├── validation/         # Walk-forward analysis
│   ├── portfolio/          # Multi-asset analysis
│   └── visualization/      # Reports & dashboards
│
├── cli/                    # Command-line interface
│   └── main.py             # Typer + Rich CLI
│
├── start_trade.sh          # Launch backend + frontend
├── stop_trade.sh           # Stop all services
└── pyproject.toml          # Project configuration
```

---

## Features

### Trading Strategies (12)

| Category | Strategies |
|----------|------------|
| **Trend Following** | MA Crossover, EMA Trend, Multi-Timeframe |
| **Mean Reversion** | Linear Regression, Bollinger + RSI |
| **ML-Based** | MLTrendFollowing, MLRSI Long/Short with Trailing |
| **Advanced** | RSILongParcialTrailingFiltered (83.3% consistency, 72.4% win rate) |

### Technical Indicators (30+)

- **Trend**: SMA, EMA, MACD, ADX, Ichimoku
- **Momentum**: RSI, Stochastic, CCI, Williams %R
- **Volatility**: Bollinger Bands, ATR, Keltner Channels
- **Volume**: OBV, VWAP, Money Flow Index
- **ML-Based**: MinMax Detection, Trend Prediction

### Optimization Algorithms

- Grid Search
- Random Search
- Bayesian Optimization (scikit-optimize)
- Genetic Algorithm
- Walk-Forward Analysis

### Performance Metrics (36+)

Sharpe Ratio, Sortino Ratio, Calmar Ratio, Max Drawdown, Win Rate, Profit Factor, VaR, Expected Shortfall, and more.

### Multi-Broker Support

- **Crypto**: 100+ exchanges via CCXT (Binance, Bybit, OKX, Coinbase, Kraken...)
- **Traditional**: Interactive Brokers (stocks, futures, options)

---

## Quick Start

### Prerequisites

- Python 3.12+
- Node.js 20+
- Git

### Installation

```bash
# Clone repository
git clone https://github.com/Pliperkiller/Trad-O.git
cd Trad-O

# Backend setup
cd Trad-loop/StrategyTrader
python -m venv venv
source venv/bin/activate  # Linux/Mac
pip install -r requirements.txt

# Frontend setup
cd ../../fyGraphr
npm install
```

### Running

```bash
# Option 1: Use the startup script
./start_trade.sh

# Option 2: Manual startup
# Terminal 1 - Backend
cd Trad-loop/StrategyTrader
uvicorn src.api:app --reload --port 8000

# Terminal 2 - Frontend
cd fyGraphr
npm run dev
```

### CLI Usage

```bash
# Install CLI
pip install -e cli/

# Available commands
trad strategy list              # List all strategies
trad backtest run --strategy ma_crossover --symbol BTC/USDT
trad optimizer bayesian --iterations 50
trad download --exchange binance --symbol ETH/USDT --timeframe 1h
trad cache clear
```

---

## API Reference

### REST Endpoints

```
GET  /api/v1/strategies           # List available strategies
GET  /api/v1/ohlcv/{exchange}/{symbol}  # Fetch OHLCV data
POST /api/v1/backtest             # Run backtest
POST /api/v1/optimize             # Run optimization
GET  /api/v1/performance/{id}     # Get performance metrics
GET  /api/v1/trades/{id}          # Get trade history
```

### WebSocket

```
ws://localhost:8000/ws/candles    # Real-time candle updates
ws://localhost:8000/ws/trades     # Live trade signals
ws://localhost:8000/ws/portfolio  # Portfolio updates
```

Swagger UI: `http://localhost:8000/docs`

---

## MinMaxer ML Module

Random Forest models trained to detect market turning points:

```python
from minmaxer import MinMaxPredictor

predictor = MinMaxPredictor()
predictor.load_models()

# Predict on OHLCV data
signals = predictor.predict(df)
# Returns: {'min_probability': 0.73, 'max_probability': 0.12}
```

**Model Performance:**
- Min detection accuracy: ~78%
- Max detection accuracy: ~75%
- False positive rate: <15%

---

## Tech Stack

| Layer | Technologies |
|-------|--------------|
| **Backend** | Python 3.12, FastAPI, Uvicorn, WebSockets |
| **Frontend** | React 19.2, TypeScript 5.9, Vite 7.2, Zustand |
| **Charting** | lightweight-charts, custom indicators |
| **Data** | pandas 2.2, numpy 1.26, scipy 1.12 |
| **ML** | scikit-learn, scikit-optimize, joblib |
| **Trading** | CCXT, ib_insync, python-binance |
| **Database** | PostgreSQL, SQLite, SQLAlchemy 2.0 |
| **CLI** | Typer 0.9, Rich 13.7 |
| **Testing** | pytest, pytest-asyncio, vitest |

---

## Related Projects

- [**LAUREN AI**](https://github.com/Pliperkiller/lauren-ai) - Local AI agent with direct Trad-O integration for strategy generation and backtesting
- [**Trad-loop**](https://github.com/Pliperkiller/Trad-loop) - Standalone version of the trading engine

---

## Roadmap

- [ ] Live trading execution
- [ ] Options strategies support
- [ ] Deep learning models (LSTM, Transformers)
- [ ] Mobile app (React Native)
- [ ] Cloud deployment (AWS/GCP)
- [ ] TradingView webhook integration

---

## License

MIT License - see [LICENSE](LICENSE) for details.

---

## Author

**Carlos Caro** ([@Pliperkiller](https://github.com/Pliperkiller))
