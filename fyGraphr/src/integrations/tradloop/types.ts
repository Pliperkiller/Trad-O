import type { Time } from 'lightweight-charts';

/**
 * Tipo de posición de trading
 */
export type PositionType = 'LONG' | 'SHORT';

/**
 * Representa un trade completo con entrada y salida
 */
export interface Trade {
  id: string;
  entryTime: Time;
  exitTime: Time;
  entryPrice: number;
  exitPrice: number;
  quantity: number;
  positionType: PositionType;
  pnl: number;
  returnPct: number;
  reason: string;
  // Campos para trades parciales (vinculación de grupo)
  isPartial?: boolean;
  parentTradeId?: number | null;
  partialSequence?: number;
  groupId?: string | null;
}

/**
 * Respuesta de la API al obtener trades
 */
export interface TradesResponse {
  trades: TradeApiResponse[];
  symbol: string;
  strategy_name: string;
  total_trades: number;
}

/**
 * Trade como viene de la API (antes de transformar)
 */
export interface TradeApiResponse {
  id: string;
  entry_time: string;
  exit_time: string;
  entry_price: number;
  exit_price: number;
  quantity: number;
  position_type: string;
  pnl: number;
  return_pct: number;
  reason: string;
}

/**
 * Métricas de rendimiento de una estrategia
 */
export interface PerformanceMetrics {
  totalTrades: number;
  winningTrades: number;
  losingTrades: number;
  winRate: number;
  profitFactor: number;
  totalReturnPct: number;
  maxDrawdownPct: number;
  finalCapital: number;
  avgWin: number;
  avgLoss: number;
  sharpeRatio: number;
}

/**
 * Información básica de una estrategia
 */
export interface StrategyInfo {
  id: string;
  name: string;
  symbol: string;
  timeframe: string;
  totalTrades: number;
  isActive: boolean;
}

/**
 * Opciones para controlar la visualización de trades en el gráfico
 */
export interface TradeDisplayOptions {
  showEntryMarkers: boolean;
  showExitMarkers: boolean;
  showConnectingLines: boolean;
  showLabels: boolean;
  highlightProfitable: boolean;
}

/**
 * Opciones por defecto para visualización
 * Por defecto solo mostramos las líneas de conexión para no saturar
 */
export const DEFAULT_DISPLAY_OPTIONS: TradeDisplayOptions = {
  showEntryMarkers: false,  // Desactivado - saturaba el gráfico
  showExitMarkers: false,   // Desactivado - saturaba el gráfico
  showConnectingLines: true,
  showLabels: false,        // Solo si hay pocos trades
  highlightProfitable: false, // Solo si hay pocos trades
};

/**
 * Colores para visualización de trades
 */
export const TRADE_COLORS = {
  // Entradas
  longEntry: '#26a69a',      // Verde teal - entrada LONG
  shortEntry: '#ef5350',     // Rojo - entrada SHORT

  // Salidas
  longExit: '#80cbc4',       // Verde teal claro - salida LONG
  shortExit: '#ef9a9a',      // Rojo claro - salida SHORT

  // Líneas de conexión
  profitLine: '#4caf50',     // Verde brillante - trade rentable
  lossLine: '#f44336',       // Rojo brillante - trade perdedor

  // Razones de cierre
  stopLoss: '#ff9800',       // Naranja - stop loss
  takeProfit: '#2196f3',     // Azul - take profit
  signalExit: '#9c27b0',     // Púrpura - salida por señal

  // Zonas
  profitZone: 'rgba(76, 175, 80, 0.08)',
  lossZone: 'rgba(244, 67, 54, 0.08)',
} as const;

/**
 * Estadísticas calculadas de una lista de trades
 */
export interface TradeStats {
  totalTrades: number;
  longTrades: number;
  shortTrades: number;
  profitableTrades: number;
  losingTrades: number;
  winRate: number;
  totalPnl: number;
  avgPnl: number;
  avgReturnPct: number;
}
