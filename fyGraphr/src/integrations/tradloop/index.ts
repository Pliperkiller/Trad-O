/**
 * Integración de Trad-loop con fyGraphr
 *
 * Este módulo permite visualizar trades de estrategias de Trad-loop
 * directamente en el gráfico de fyGraphr.
 *
 * @example
 * ```tsx
 * import { useTrades, TradeOverlay } from './integrations/tradloop';
 *
 * function MyChart() {
 *   const {
 *     trades,
 *     tradeAnnotations,
 *     fetchTrades,
 *     isLoading
 *   } = useTrades({ apiBaseUrl: 'http://localhost:8000' });
 *
 *   // Cargar trades
 *   await fetchTrades('mi-estrategia');
 *
 *   // Las anotaciones se pueden usar directamente con setAnnotations
 * }
 * ```
 */

// Tipos
export type {
  Trade,
  TradesResponse,
  TradeApiResponse,
  PerformanceMetrics,
  StrategyInfo,
  PositionType,
  TradeDisplayOptions,
  TradeStats,
} from './types';

// Constantes
export { TRADE_COLORS, DEFAULT_DISPLAY_OPTIONS } from './types';

// Funciones de conversión
export {
  convertTradesToAnnotations,
  convertBacktestTradesToTrades,
  convertBacktestTradeToTrade,
  filterTradesByTimeRange,
  groupTradesByType,
  calculateTradeStats,
} from './tradeConverter';

// Hook principal de trades
export { useTrades } from './useTrades';

// Hooks de datos (DataExtractor)
export { useExchanges, usePopularExchanges } from './useExchanges';
export { useOHLCV, isEndDateToday, calculateStartDate } from './useOHLCV';
export type { FetchOHLCVParams } from './useOHLCV';

// Hook de velas en vivo (WebSocket)
export { useLiveCandles } from './useLiveCandles';

// Hooks de backtest y optimizacion
export { useBacktest } from './useBacktest';
export type {
  StrategyDefinition,
  BacktestRequest,
  BacktestResult,
  BacktestTrade,
  BacktestMetrics,
} from './useBacktest';

export { useOptimization, OPTIMIZATION_METHODS, OBJECTIVE_METRICS } from './useOptimization';
export type {
  OptimizationRequest,
  OptimizationParameterRange,
  OptimizationResult,
  OptimizationResultEntry,
  OptimizationMethod,
} from './useOptimization';

// Hook de paper trading
export { usePaperTrading } from './usePaperTrading';
export type {
  PaperTradingStrategyInfo,
  PaperTradingSessionRequest,
  PaperTradingSession,
  PaperTradingSessionState,
  PaperTradingState,
  PaperTradingPosition,
  PaperTradingTrade,
  WebSocketStatus,
} from './usePaperTrading';

// Cliente API centralizado
export {
  setApiBaseUrl,
  getApiBaseUrl,
  healthCheck,
  getExchanges,
  getExchangeInfo,
  getSymbols,
  getSymbolsCatalog,
  getOHLCV,
  getStrategies,
  AVAILABLE_TIMEFRAMES,
  ApiError,
} from './apiClient';

export type {
  ExchangeCategory,
  ExchangesResponse,
  ExchangeInfo,
  SymbolsResponse,
  SymbolsCatalogResponse,
  OHLCVCandle,
  OHLCVResponse,
  GetOHLCVParams,
  TimeframeValue,
} from './apiClient';

// Componente UI
export { TradeOverlay } from './TradeOverlay';
