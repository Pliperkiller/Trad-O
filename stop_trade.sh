#!/bin/bash
# Detiene los servicios de trading (Trad-loop API + fyGraphr)
# Funciona tanto para modo desarrollo como produccion

echo "=== Deteniendo servicios de trading ==="

# Detener Trad-loop API (uvicorn o python -m)
if pgrep -f "uvicorn strategytrader.api:app" > /dev/null || pgrep -f "python -m strategytrader.api" > /dev/null; then
    echo "[1/2] Deteniendo Trad-loop API..."
    pkill -f "uvicorn strategytrader.api:app" 2>/dev/null
    pkill -f "python -m strategytrader.api" 2>/dev/null
    echo "      Detenido"
else
    echo "[1/2] Trad-loop API no estaba corriendo"
fi

# Detener fyGraphr (dev o prod)
FYGRAPHR_RUNNING=false

# Verificar modo desarrollo (vite dev)
if pgrep -f "vite.*fyGraphr" > /dev/null || pgrep -f "node.*fyGraphr.*vite" > /dev/null; then
    FYGRAPHR_RUNNING=true
fi

# Verificar modo produccion (vite preview)
if pgrep -f "vite preview" > /dev/null; then
    FYGRAPHR_RUNNING=true
fi

if [ "$FYGRAPHR_RUNNING" = true ]; then
    echo "[2/2] Deteniendo fyGraphr..."
    # Modo desarrollo
    pkill -f "vite.*fyGraphr" 2>/dev/null
    pkill -f "node.*fyGraphr.*vite" 2>/dev/null
    pkill -f "fyGraphr/node_modules/.bin/vite" 2>/dev/null
    # Modo produccion
    pkill -f "vite preview" 2>/dev/null
    echo "      Detenido"
else
    echo "[2/2] fyGraphr no estaba corriendo"
fi

echo ""
echo "=== Servicios detenidos ==="
