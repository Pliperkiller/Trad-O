#!/bin/bash
# Inicia los servicios de trading en MODO PRODUCCION
# El frontend se compila y sirve estáticamente (sin hot reload)
# Usar este modo para evitar reinicios cuando se editan archivos
# Si los servicios ya están corriendo, los reinicia automáticamente

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Verificar si ya hay procesos corriendo
TRADLOOP_RUNNING=false
FYGRAPHR_RUNNING=false

if pgrep -f "uvicorn strategytrader.api:app" > /dev/null; then
    TRADLOOP_RUNNING=true
fi

if pgrep -f "vite preview" > /dev/null || pgrep -f "vite.*fyGraphr" > /dev/null; then
    FYGRAPHR_RUNNING=true
fi

if [ "$TRADLOOP_RUNNING" = true ] || [ "$FYGRAPHR_RUNNING" = true ]; then
    echo "=== Reiniciando servicios de trading (PRODUCCION) ==="
    echo ""
    echo "Servicios detectados corriendo, deteniendo primero..."

    # Detener procesos existentes
    pkill -f "uvicorn strategytrader.api:app" 2>/dev/null
    pkill -f "python -m strategytrader.api" 2>/dev/null
    pkill -f "vite.*fyGraphr" 2>/dev/null
    pkill -f "vite preview" 2>/dev/null
    pkill -f "fyGraphr/node_modules/.bin/vite" 2>/dev/null

    sleep 2
    echo "      Servicios detenidos"
    echo ""
else
    echo "=== Iniciando servicios de trading (PRODUCCION) ==="
fi

# Iniciar Trad-loop API (sin hot reload en producción)
echo "[1/3] Iniciando Trad-loop API..."
cd "$SCRIPT_DIR/Trad-loop/StrategyTrader"
source "$SCRIPT_DIR/Trad-loop/StrategyTrader/venv/bin/activate"
nohup uvicorn strategytrader.api:app --host 0.0.0.0 --port 8000 > /tmp/tradloop.log 2>&1 &
TRADLOOP_PID=$!
echo "      PID: $TRADLOOP_PID"

# Esperar a que el API esté listo
sleep 2
if curl -s http://localhost:8000/ > /dev/null 2>&1; then
    echo "      Trad-loop API corriendo en http://localhost:8000"
else
    echo "      [WARN] Trad-loop API aun iniciando..."
fi

# Compilar fyGraphr
echo "[2/3] Compilando fyGraphr (build de produccion)..."
cd "$SCRIPT_DIR/fyGraphr"
npm run build > /tmp/fygraphr_build.log 2>&1
if [ $? -eq 0 ]; then
    echo "      Build completado"
else
    echo "      [ERROR] Fallo el build. Ver /tmp/fygraphr_build.log"
    exit 1
fi

# Iniciar fyGraphr en modo preview (producción)
echo "[3/3] Iniciando fyGraphr (modo produccion)..."
nohup npm run preview -- --host 0.0.0.0 > /tmp/fygraphr.log 2>&1 &
FYGRAPHR_PID=$!
echo "      PID: $FYGRAPHR_PID"

# Esperar a que fyGraphr esté listo
sleep 2
if curl -s http://localhost:4173/ > /dev/null 2>&1; then
    echo "      fyGraphr corriendo en http://localhost:4173"
else
    echo "      [WARN] fyGraphr aun iniciando..."
fi

echo ""
echo "=== Servicios listos (PRODUCCION) ==="
echo ""
echo "URLs:"
echo "  - Backend:  http://localhost:8000"
echo "  - Frontend: http://localhost:4173  (produccion, sin hot reload)"
echo ""
echo "Logs:"
echo "  - Trad-loop: /tmp/tradloop.log"
echo "  - fyGraphr:  /tmp/fygraphr.log"
echo "  - Build:     /tmp/fygraphr_build.log"
echo ""
echo "Para detener: ./stop_trade.sh"
