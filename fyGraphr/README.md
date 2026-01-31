# fyGraphr

Aplicacion web interactiva para visualizacion de graficos de trading con soporte para indicadores tecnicos y anotaciones.

## Caracteristicas

- **Graficos de velas (Candlestick)**: Visualizacion de datos OHLCV con zoom y navegacion
- **Indicadores tecnicos**: RSI, MACD con paneles separados y configuracion personalizable
- **Anotaciones**: Herramientas para agregar lineas, texto y marcadores en el grafico
- **Carga de datos CSV**: Importacion de datos historicos desde archivos CSV
- **Persistencia**: Guardado automatico de configuraciones e indicadores en localStorage

## Tecnologias

- React 19
- TypeScript
- Vite
- [Lightweight Charts](https://github.com/nickvader/lightweight-charts) (TradingView)
- Zustand (state management)
- Immer

## Instalacion

```bash
# Clonar el repositorio
git clone https://github.com/Pliperkiller/fyGraphr.git
cd fyGraphr

# Instalar dependencias
npm install

# Iniciar servidor de desarrollo
npm run dev
```

## Scripts disponibles

| Comando | Descripcion |
|---------|-------------|
| `npm run dev` | Inicia el servidor de desarrollo |
| `npm run build` | Compila el proyecto para produccion |
| `npm run preview` | Previsualiza la build de produccion |
| `npm run lint` | Ejecuta ESLint |

## Uso

1. Ejecuta `npm run dev` para iniciar la aplicacion
2. Carga un archivo CSV con datos OHLCV (Open, High, Low, Close, Volume)
3. Agrega indicadores tecnicos desde la barra de herramientas
4. Usa las herramientas de anotacion para marcar puntos de interes

### Formato CSV esperado

El archivo CSV debe contener las siguientes columnas:
- `timestamp` o `date`: Fecha/hora del registro
- `open`: Precio de apertura
- `high`: Precio maximo
- `low`: Precio minimo
- `close`: Precio de cierre
- `volume`: Volumen (opcional)

## Estructura del proyecto

```
src/
├── components/
│   ├── Annotations/       # Herramientas de anotacion
│   ├── CandlestickChart/  # Grafico principal de velas
│   ├── Controls/          # Toolbar y controles
│   ├── IndicatorPanels/   # Paneles RSI, MACD
│   └── TradingChart/      # Componente contenedor principal
├── hooks/                 # Custom hooks
├── services/              # Logica de negocio (parser CSV, indicadores)
├── styles/                # Estilos globales
└── types/                 # Definiciones TypeScript
```

## Licencia

MIT
