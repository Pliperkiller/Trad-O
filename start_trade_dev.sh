#!/bin/bash
# Inicia o reinicia los servicios de trading (Trad-loop API + fyGraphr)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== Iniciando servicios de trading ==="

# Matar procesos existentes si los hay
pkill -f "uvicorn strategytrader.api:app" 2>/dev/null
pkill -f "python -m strategytrader.api" 2>/dev/null
pkill -f "vite.*fyGraphr" 2>/dev/null
sleep 1

# Iniciar Trad-loop API con hot reload
echo "[1/2] Iniciando Trad-loop API (hot reload habilitado)..."
cd "$SCRIPT_DIR/Trad-loop/StrategyTrader"
source "$SCRIPT_DIR/Trad-loop/StrategyTrader/venv/bin/activate"
nohup uvicorn strategytrader.api:app --reload --host 0.0.0.0 --port 8000 > /tmp/tradloop.log 2>&1 &
TRADLOOP_PID=$!
echo "      PID: $TRADLOOP_PID"

# Esperar a que el API esté listo
sleep 2
if curl -s http://localhost:8000/ > /dev/null 2>&1; then
    echo "      Trad-loop API corriendo en http://localhost:8000"
else
    echo "      [WARN] Trad-loop API aun iniciando..."
fi

# Iniciar fyGraphr
echo "[2/2] Iniciando fyGraphr..."
cd "$SCRIPT_DIR/fyGraphr"
nohup npm run dev > /tmp/fygraphr.log 2>&1 &
FYGRAPHR_PID=$!
echo "      PID: $FYGRAPHR_PID"

# Esperar a que fyGraphr esté listo
sleep 3
if curl -s http://localhost:5173/ > /dev/null 2>&1; then
    echo "      fyGraphr corriendo en http://localhost:5173"
else
    echo "      [WARN] fyGraphr aun iniciando..."
fi

echo ""
echo "=== Servicios iniciados ==="
echo "Logs:"
echo "  - Trad-loop: /tmp/tradloop.log"
echo "  - fyGraphr:  /tmp/fygraphr.log"
echo ""
echo "Para detener: ./stop_trade.sh"
