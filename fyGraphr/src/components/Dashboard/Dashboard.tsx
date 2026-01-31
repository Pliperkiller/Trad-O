import { useState, useCallback, useRef } from 'react';
import { TradingChart, type TradingChartRef } from '../TradingChart';
import { ChartMenu } from '../ChartMenu';
import { StrategyControl } from '../StrategyControl';
import { TradeNavigatorPanel } from '../TradeNavigator';
import { TimezoneSelector } from '../Controls';
import { useLiveCandles, type BacktestTrade } from '../../integrations/tradloop';
import { useTimezoneStore } from '../../stores/timezoneStore';
import { formatTime } from '../../utils/timezone';
import type { CandleData, VolumeData, OHLCVData, Timeframe } from '../../types/ohlcv';
import styles from './Dashboard.module.css';

/**
 * Dashboard unificado que integra:
 * - ChartMenu: Seleccion de exchange, simbolo, temporalidad y fechas
 * - TradingChart: Visualizacion de velas con indicadores y anotaciones
 * - Live mode: Actualizaciones en tiempo real via WebSocket
 * - (Futuro) StrategyControl: Control de backtests, optimizacion y paper trading
 */
export function Dashboard() {
  const timezone = useTimezoneStore((state) => state.timezone);
  const [currentSymbol, setCurrentSymbol] = useState<string>('');
  const [currentExchange, setCurrentExchange] = useState<string>('');
  const [currentTimeframe, setCurrentTimeframe] = useState<Timeframe>('1h');
  const [isLiveMode, setIsLiveMode] = useState(false);
  const [chartData, setChartData] = useState<OHLCVData[]>([]);
  // Datos completos incluyendo warmup para cálculo de indicadores
  const [indicatorData, setIndicatorData] = useState<OHLCVData[]>([]);
  const [warmupCount, setWarmupCount] = useState<number>(0);
  const [showStrategyPanel, setShowStrategyPanel] = useState(false);
  const [dateRange, setDateRange] = useState<{ start?: Date; end?: Date }>({});
  // Trades de backtest para mostrar en el grafico
  const [backtestTrades, setBacktestTrades] = useState<BacktestTrade[]>([]);
  // ID del trade seleccionado para resaltar
  const [selectedTradeId, setSelectedTradeId] = useState<number | null>(null);
  // Estado del menú colapsable
  const [isMenuCollapsed, setIsMenuCollapsed] = useState(false);
  // Train/Test split para optimización (0-100, null = no mostrar)
  const [trainTestSplit, setTrainTestSplit] = useState<number | null>(null);
  // Estado del panel de navegación de trades
  const [showTradeNavigator, setShowTradeNavigator] = useState(false);
  const [selectedTradeIndex, setSelectedTradeIndex] = useState(-1);
  // Datos locales (para backtest con CSV importado)
  const [localOHLCVData, setLocalOHLCVData] = useState<OHLCVData[] | null>(null);
  const [isLocalData, setIsLocalData] = useState(false);

  // Ref para forzar re-render del chart cuando cambian los datos
  const chartKeyRef = useRef(0);

  // Ref para acceder a métodos del TradingChart
  const tradingChartRef = useRef<TradingChartRef>(null);

  /**
   * Callback para actualizar velas en tiempo real
   */
  const handleLiveCandle = useCallback((candle: CandleData, isClosed: boolean) => {
    setChartData((prevData) => {
      if (prevData.length === 0) return prevData;

      const newCandle: OHLCVData = {
        timestamp: candle.time as number,
        open: candle.open,
        high: candle.high,
        low: candle.low,
        close: candle.close,
      };

      if (isClosed) {
        // Vela cerrada: agregar como nueva vela
        // Verificar que no sea duplicada
        const lastCandle = prevData[prevData.length - 1];
        if (lastCandle && lastCandle.timestamp === newCandle.timestamp) {
          // Actualizar ultima vela en lugar de agregar
          return [...prevData.slice(0, -1), newCandle];
        }
        return [...prevData, newCandle];
      } else {
        // Vela en progreso: actualizar la ultima
        const lastCandle = prevData[prevData.length - 1];
        if (lastCandle && lastCandle.timestamp === newCandle.timestamp) {
          return [...prevData.slice(0, -1), newCandle];
        }
        // Si el timestamp es diferente, es una nueva vela
        return [...prevData, newCandle];
      }
    });
  }, []);

  /**
   * Hook de velas en vivo
   */
  const {
    connectionState,
    lastUpdate,
    error: liveError,
  } = useLiveCandles({
    exchange: currentExchange,
    symbol: currentSymbol,
    timeframe: currentTimeframe,
    enabled: isLiveMode && chartData.length > 0,
    onCandle: handleLiveCandle,
  });

  /**
   * Convierte CandleData[] y VolumeData[] a OHLCVData[]
   * para pasarlo a TradingChart
   */
  const convertToOHLCVData = useCallback(
    (candles: CandleData[], volume: VolumeData[]): OHLCVData[] => {
      return candles.map((candle, index) => ({
        timestamp: candle.time as number,
        open: candle.open,
        high: candle.high,
        low: candle.low,
        close: candle.close,
        volume: volume[index]?.value,
      }));
    },
    []
  );

  /**
   * Maneja la carga de datos desde ChartMenu
   * @param candles - Velas para mostrar (sin warmup)
   * @param volume - Volumen para mostrar (sin warmup)
   * @param startDate - Fecha inicio
   * @param endDate - Fecha fin
   * @param allCandles - Todas las velas incluyendo warmup (para indicadores)
   * @param warmup - Número de velas de warmup
   * @param ohlcvData - Datos OHLCV originales (para backtest con datos locales)
   * @param isLocal - Indica si los datos son de archivo local
   */
  const handleDataLoaded = useCallback(
    (
      candles: CandleData[],
      volume: VolumeData[],
      startDate?: Date,
      endDate?: Date,
      allCandles?: CandleData[],
      warmup?: number,
      ohlcvData?: OHLCVData[],
      isLocal?: boolean
    ) => {
      // Si es datos locales con OHLCV original, usarlo directamente para preservar señales
      const displayData = isLocal && ohlcvData ? ohlcvData : convertToOHLCVData(candles, volume);
      setChartData(displayData);

      // Datos para indicadores (con warmup)
      if (allCandles && allCandles.length > 0) {
        // Crear volume array completo (con valores vacíos para warmup si no hay volumen)
        const fullVolume: VolumeData[] = allCandles.map((c, i) => ({
          time: c.time,
          value: i < (warmup || 0) ? 0 : (volume[i - (warmup || 0)]?.value || 0),
          color: 'rgba(38, 166, 154, 0.5)',
        }));
        const fullData = convertToOHLCVData(allCandles, fullVolume);
        setIndicatorData(fullData);
        setWarmupCount(warmup || 0);
      } else {
        // Sin warmup, usar los mismos datos
        setIndicatorData(displayData);
        setWarmupCount(0);
      }

      // Guardar datos locales para backtest
      if (isLocal && ohlcvData) {
        setLocalOHLCVData(ohlcvData);
        setIsLocalData(true);
      } else {
        setLocalOHLCVData(null);
        setIsLocalData(false);
      }

      setDateRange({ start: startDate, end: endDate });
      // Forzar re-render del chart
      chartKeyRef.current += 1;
      // Auto-colapsar menú al cargar datos
      setIsMenuCollapsed(true);
    },
    [convertToOHLCVData]
  );

  /**
   * Maneja trades de backtest para mostrar en el grafico
   */
  const handleBacktestTrades = useCallback((trades: BacktestTrade[]) => {
    setBacktestTrades(trades);
    setSelectedTradeIndex(-1);
    setShowTradeNavigator(trades.length > 0);
    console.log('Backtest trades loaded:', trades.length);
  }, []);

  /**
   * Maneja la selección de un trade por índice (desde el navegador de trades)
   */
  const handleSelectTradeIndex = useCallback((index: number) => {
    console.log('[Dashboard] handleSelectTradeIndex called:', index);
    setSelectedTradeIndex(index);

    const trade = backtestTrades[index];
    console.log('[Dashboard] Trade found:', trade ? { id: trade.id, entry_time: trade.entry_time } : null);
    if (trade) {
      // Actualizar ID del trade seleccionado para resaltar
      setSelectedTradeId(trade.id);

      if (tradingChartRef.current) {
        // Convertir tiempos a timestamp
        const entryTimestamp = new Date(trade.entry_time).getTime() / 1000;
        const exitTimestamp = new Date(trade.exit_time).getTime() / 1000;
        console.log('[Dashboard] Navigating to trade:', { entryTimestamp, exitTimestamp });
        // Navegar al trade con zoom adecuado
        tradingChartRef.current.navigateToTrade(entryTimestamp, exitTimestamp);
      } else {
        console.warn('[Dashboard] tradingChartRef.current is null!');
      }
    }
  }, [backtestTrades]);

  /**
   * Restablece el backtest (limpia trades y marcas)
   */
  const handleResetBacktest = useCallback(() => {
    setBacktestTrades([]);
    setSelectedTradeId(null);
    setSelectedTradeIndex(-1);
    setShowTradeNavigator(false);
  }, []);

  /**
   * Maneja cambio de simbolo
   */
  const handleSymbolChange = useCallback((symbol: string, exchange: string) => {
    setCurrentSymbol(symbol);
    setCurrentExchange(exchange);
  }, []);

  /**
   * Maneja cambio de timeframe
   */
  const handleTimeframeChange = useCallback((timeframe: string) => {
    setCurrentTimeframe(timeframe as Timeframe);
  }, []);

  /**
   * Maneja cambio de modo live
   */
  const handleLiveModeChange = useCallback((isLive: boolean) => {
    setIsLiveMode(isLive);
  }, []);

  /**
   * Formatea la hora de la ultima actualizacion usando timezone seleccionado
   */
  const formatLastUpdate = (date: Date | null): string => {
    if (!date) return '';
    return formatTime(date.getTime(), timezone);
  };

  return (
    <div className={styles.dashboard}>
      {/* Header con info actual */}
      <header className={styles.header}>
        <div className={styles.headerLeft}>
          <h1 className={styles.title}>fyGraphr</h1>
          {currentSymbol && (
            <div className={styles.currentInfo}>
              <span className={styles.exchange}>{currentExchange}</span>
              <span className={styles.symbol}>{currentSymbol}</span>
              <span className={styles.timeframe}>{currentTimeframe}</span>
              {isLiveMode && <span className={styles.liveBadge}>LIVE</span>}
            </div>
          )}
        </div>
        <div className={styles.headerRight}>
          {isLiveMode && connectionState && (
            <span className={`${styles.connectionStatus} ${styles[connectionState]}`}>
              {connectionState === 'connected' ? 'Conectado' :
               connectionState === 'connecting' ? 'Conectando...' :
               connectionState === 'error' ? 'Error' : 'Desconectado'}
            </span>
          )}
          {isLiveMode && lastUpdate && (
            <span className={styles.lastUpdate}>
              Actualizado: {formatLastUpdate(lastUpdate)}
            </span>
          )}
          {liveError && (
            <span className={styles.liveError} title={liveError}>WS Error</span>
          )}
          {chartData.length > 0 && (
            <span className={styles.candleCount}>{chartData.length} velas</span>
          )}
          <TimezoneSelector />
          {chartData.length > 0 && (
            <button
              className={styles.strategyToggle}
              onClick={() => setShowStrategyPanel((prev) => !prev)}
              title={showStrategyPanel ? 'Ocultar estrategias' : 'Mostrar estrategias'}
            >
              {showStrategyPanel ? 'Ocultar Panel' : 'Estrategias'}
            </button>
          )}
        </div>
      </header>

      {/* Menu de configuracion del chart */}
      <div className={`${styles.menuContainer} ${isMenuCollapsed ? styles.menuCollapsed : ''}`}>
        <button
          className={styles.menuToggle}
          onClick={() => setIsMenuCollapsed(prev => !prev)}
          title={isMenuCollapsed ? 'Expandir menú' : 'Colapsar menú'}
        >
          {isMenuCollapsed ? '▼' : '▲'}
        </button>
        <ChartMenu
          onDataLoaded={handleDataLoaded}
          onSymbolChange={handleSymbolChange}
          onTimeframeChange={handleTimeframeChange}
          onLiveModeChange={handleLiveModeChange}
          collapsed={isMenuCollapsed}
        />
      </div>

      {/* Area principal con chart y sidebar opcional */}
      <div className={styles.mainArea}>
        <main className={styles.chartArea}>
          {chartData.length > 0 ? (
            <TradingChart
              ref={tradingChartRef}
              key={chartKeyRef.current}
              initialData={chartData}
              indicatorData={indicatorData}
              warmupCount={warmupCount}
              initialConfig={{
                symbol: currentSymbol,
                timeframe: currentTimeframe,
                theme: 'dark',
              }}
              className={styles.chart}
              backtestTrades={backtestTrades}
              selectedTradeId={selectedTradeId}
              trainTestSplit={trainTestSplit}
            />
          ) : (
            <div className={styles.placeholder}>
              <div className={styles.placeholderContent}>
                <svg
                  className={styles.placeholderIcon}
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.5"
                >
                  <path d="M3 3v18h18" />
                  <path d="M7 14l4-4 4 4 5-5" />
                </svg>
                <h2 className={styles.placeholderTitle}>Selecciona un activo</h2>
                <p className={styles.placeholderText}>
                  Usa el menu de arriba para seleccionar un exchange, simbolo y
                  rango de fechas, luego haz clic en "Cargar Datos"
                </p>
              </div>
            </div>
          )}
        </main>

        {/* Panel lateral de estrategias - siempre montado para preservar estado */}
        {chartData.length > 0 && (
          <aside className={`${styles.sidebar} ${!showStrategyPanel ? styles.sidebarHidden : ''}`}>
            <StrategyControl
              exchange={currentExchange}
              symbol={currentSymbol}
              timeframe={currentTimeframe}
              startDate={dateRange.start}
              endDate={dateRange.end}
              onBacktestTrades={handleBacktestTrades}
              onResetBacktest={handleResetBacktest}
              trainTestSplit={trainTestSplit}
              onTrainTestSplitChange={setTrainTestSplit}
              localOHLCVData={localOHLCVData}
              isLocalData={isLocalData}
            />
          </aside>
        )}
      </div>

      {/* Panel de navegación de trades - debajo del gráfico */}
      {showTradeNavigator && backtestTrades.length > 0 && (
        <TradeNavigatorPanel
          trades={backtestTrades}
          selectedIndex={selectedTradeIndex}
          onSelectIndex={handleSelectTradeIndex}
          onReset={handleResetBacktest}
        />
      )}
    </div>
  );
}

export default Dashboard;
