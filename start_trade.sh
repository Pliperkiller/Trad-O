#!/bin/bash

# Script para iniciar Trad-O (Backend + Frontend)
# Backend: http://0.0.0.0:8000 (accesible desde otras máquinas)
# Frontend: http://localhost:5173

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Colores para output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}=== Iniciando Trad-O ===${NC}"

# Iniciar Backend
echo -e "${YELLOW}Iniciando Backend (FastAPI)...${NC}"
cd "$SCRIPT_DIR/Trad-loop/StrategyTrader"

if [ -d "venv" ]; then
    source venv/bin/activate
fi

uvicorn strategytrader.api:app --host 0.0.0.0 --port 8000 --reload > /tmp/tradloop.log 2>&1 &
BACKEND_PID=$!
echo $BACKEND_PID > /tmp/tradloop.pid

sleep 2

if ps -p $BACKEND_PID > /dev/null; then
    echo -e "${GREEN}✓ Backend iniciado (PID: $BACKEND_PID)${NC}"
    echo -e "  API: http://0.0.0.0:8000"
    echo -e "  Docs: http://localhost:8000/docs"
    echo -e "  Logs: /tmp/tradloop.log"
else
    echo -e "${RED}✗ Error iniciando Backend. Ver /tmp/tradloop.log${NC}"
fi

# Iniciar Frontend
echo -e "${YELLOW}Iniciando Frontend (React)...${NC}"
cd "$SCRIPT_DIR/fyGraphr"

if [ -f "package.json" ]; then
    npm run dev > /tmp/fygraphr.log 2>&1 &
    FRONTEND_PID=$!
    echo $FRONTEND_PID > /tmp/fygraphr.pid

    sleep 3

    if ps -p $FRONTEND_PID > /dev/null; then
        echo -e "${GREEN}✓ Frontend iniciado (PID: $FRONTEND_PID)${NC}"
        echo -e "  URL: http://localhost:5173"
        echo -e "  Logs: /tmp/fygraphr.log"
    else
        echo -e "${RED}✗ Error iniciando Frontend. Ver /tmp/fygraphr.log${NC}"
    fi
else
    echo -e "${YELLOW}⚠ Frontend no encontrado en fyGraphr/${NC}"
fi

echo ""
echo -e "${GREEN}=== Trad-O iniciado ===${NC}"
echo -e "Para detener: ./stop_trade.sh"
