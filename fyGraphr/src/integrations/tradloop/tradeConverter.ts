import type { Time } from 'lightweight-charts';
import type {
  Annotations,
  LineAnnotation,
  TextAnnotation,
  RectangleAnnotation,
} from '../../types/annotations';
import type { Trade, TradeDisplayOptions } from './types';
import { TRADE_COLORS, DEFAULT_DISPLAY_OPTIONS } from './types';
import type { BacktestTrade } from './apiClient';

/**
 * Convierte un BacktestTrade (del resultado de backtest) al formato Trade interno.
 * Esto permite reutilizar el sistema de visualizacion existente.
 */
export function convertBacktestTradeToTrade(backtestTrade: BacktestTrade): Trade {
  // Convertir ISO string a Unix timestamp (segundos)
  const entryDate = new Date(backtestTrade.entry_time);
  const exitDate = new Date(backtestTrade.exit_time);

  // Validar que las fechas son válidas y no son de 1970 (señal de timestamps incorrectos)
  const entryTime = Math.floor(entryDate.getTime() / 1000);
  const exitTime = Math.floor(exitDate.getTime() / 1000);

  // Detectar timestamps sospechosos (antes del año 2000 = probablemente error)
  const year2000Unix = 946684800; // 2000-01-01 00:00:00 UTC
  if (entryTime < year2000Unix || exitTime < year2000Unix) {
    console.warn(
      `[tradeConverter] Trade ${backtestTrade.id} tiene timestamps sospechosos:`,
      `entry_time="${backtestTrade.entry_time}" -> ${entryDate.toISOString()}`,
      `exit_time="${backtestTrade.exit_time}" -> ${exitDate.toISOString()}`,
      'Esto puede indicar un problema con los datos OHLCV del backend.'
    );
  }

  return {
    id: String(backtestTrade.id),
    entryTime: entryTime as Time,
    exitTime: exitTime as Time,
    entryPrice: backtestTrade.entry_price,
    exitPrice: backtestTrade.exit_price,
    quantity: backtestTrade.quantity,
    positionType: backtestTrade.position_type,
    pnl: backtestTrade.pnl,
    returnPct: backtestTrade.return_pct,
    reason: backtestTrade.reason,
    // Campos para trades parciales (vinculación de grupo)
    isPartial: backtestTrade.is_partial ?? false,
    parentTradeId: backtestTrade.parent_trade_id ?? null,
    partialSequence: backtestTrade.partial_sequence ?? 1,
    groupId: backtestTrade.group_id ?? null,
  };
}

/**
 * Convierte un array de BacktestTrade a Trade[]
 */
export function convertBacktestTradesToTrades(backtestTrades: BacktestTrade[]): Trade[] {
  return backtestTrades.map(convertBacktestTradeToTrade);
}

/**
 * Genera un ID único para anotaciones basado en el trade
 */
function generateAnnotationId(tradeId: string, type: string): string {
  return `trade-${tradeId}-${type}`;
}

/**
 * Agrupa trades por group_id
 * Retorna un Map donde la key es el groupId y el value es el array de trades
 */
export function groupTradesByGroupId(trades: Trade[]): Map<string, Trade[]> {
  const groups = new Map<string, Trade[]>();

  for (const trade of trades) {
    if (trade.groupId) {
      const existing = groups.get(trade.groupId) || [];
      existing.push(trade);
      groups.set(trade.groupId, existing);
    }
  }

  // Ordenar trades dentro de cada grupo por partialSequence
  for (const [groupId, groupTrades] of groups) {
    groupTrades.sort((a, b) => (a.partialSequence ?? 1) - (b.partialSequence ?? 1));
    groups.set(groupId, groupTrades);
  }

  return groups;
}

/**
 * Estadísticas consolidadas de un grupo de trades
 */
export interface GroupStats {
  totalPnl: number;
  totalReturnPct: number;
  totalQuantity: number;
  totalParts: number;
  entryPrice: number;
  avgExitPrice: number;
  entryTime: Time;
  lastExitTime: Time;
}

/**
 * Calcula estadísticas consolidadas de un grupo de trades
 */
export function calculateGroupStats(trades: Trade[]): GroupStats {
  if (trades.length === 0) {
    return {
      totalPnl: 0,
      totalReturnPct: 0,
      totalQuantity: 0,
      totalParts: 0,
      entryPrice: 0,
      avgExitPrice: 0,
      entryTime: 0 as Time,
      lastExitTime: 0 as Time,
    };
  }

  const totalPnl = trades.reduce((sum, t) => sum + t.pnl, 0);
  const totalQuantity = trades.reduce((sum, t) => sum + t.quantity, 0);
  const totalParts = trades.length;

  // Entry price es el mismo para todos (misma posición original)
  const entryPrice = trades[0].entryPrice;
  const entryTime = trades[0].entryTime;

  // Exit price promedio ponderado por cantidad
  const weightedExitSum = trades.reduce((sum, t) => sum + t.exitPrice * t.quantity, 0);
  const avgExitPrice = totalQuantity > 0 ? weightedExitSum / totalQuantity : 0;

  // Total return % basado en PnL consolidado
  const totalPositionValue = entryPrice * totalQuantity;
  const totalReturnPct = totalPositionValue > 0 ? (totalPnl / totalPositionValue) * 100 : 0;

  // Último tiempo de salida
  const lastExitTime = trades[trades.length - 1].exitTime;

  return {
    totalPnl,
    totalReturnPct,
    totalQuantity,
    totalParts,
    entryPrice,
    avgExitPrice,
    entryTime,
    lastExitTime,
  };
}

/**
 * Determina el color de la línea de conexión basado en el resultado
 */
function getConnectionLineColor(trade: Trade): string {
  if (trade.reason === 'Stop Loss') {
    return TRADE_COLORS.stopLoss;
  }
  if (trade.reason === 'Take Profit') {
    return TRADE_COLORS.takeProfit;
  }
  return trade.pnl > 0 ? TRADE_COLORS.profitLine : TRADE_COLORS.lossLine;
}

/**
 * Crea líneas para visualizar trades
 * Solo usamos líneas diagonales que conectan entrada-salida (más limpio)
 * Trades parciales usan líneas punteadas
 */
function createTradeLines(
  trade: Trade,
  options: TradeDisplayOptions
): LineAnnotation[] {
  const lines: LineAnnotation[] = [];
  const isProfitable = trade.pnl > 0;
  const isPartial = trade.isPartial === true;

  // Solo línea diagonal conectando entrada y salida
  if (options.showConnectingLines) {
    const lineColor = getConnectionLineColor(trade);
    lines.push({
      id: generateAnnotationId(trade.id, 'connection'),
      type: 'diagonal',
      startPoint: {
        time: trade.entryTime,
        price: trade.entryPrice,
      },
      endPoint: {
        time: trade.exitTime,
        price: trade.exitPrice,
      },
      color: lineColor,
      lineWidth: isProfitable ? 3 : 2,  // Más gruesas: ganadores 3px, perdedores 2px
      lineStyle: isPartial ? 'dashed' : 'solid',  // Punteado para trades parciales
    });
  }

  return lines;
}

/**
 * Crea anotaciones de texto para mostrar información del trade
 * Solo se muestra si hay pocos trades para no saturar
 */
function createTradeLabels(
  trade: Trade,
  options: TradeDisplayOptions,
  totalTrades: number
): TextAnnotation[] {
  const texts: TextAnnotation[] = [];

  // No mostrar labels si hay muchos trades o está desactivado
  if (!options.showLabels || totalTrades > 20) return texts;

  const isProfitable = trade.pnl > 0;
  const exitColor = isProfitable ? TRADE_COLORS.profitLine : TRADE_COLORS.lossLine;
  const pnlText = `${isProfitable ? '+' : ''}${trade.returnPct.toFixed(1)}%`;

  // Solo etiqueta de resultado en el punto de salida
  texts.push({
    id: generateAnnotationId(trade.id, 'exit-label'),
    time: trade.exitTime,
    price: trade.exitPrice,
    text: pnlText,
    fontSize: 9,
    color: exitColor,
    backgroundColor: 'rgba(26, 26, 46, 0.7)',
  });

  return texts;
}

/**
 * Crea rectángulo para resaltar la zona del trade
 */
function createTradeZone(
  trade: Trade,
  options: TradeDisplayOptions
): RectangleAnnotation | null {
  if (!options.highlightProfitable) return null;

  const isProfitable = trade.pnl > 0;
  const minPrice = Math.min(trade.entryPrice, trade.exitPrice);
  const maxPrice = Math.max(trade.entryPrice, trade.exitPrice);

  // Agregar un pequeño margen para que la zona sea visible
  const priceRange = maxPrice - minPrice;
  const margin = priceRange * 0.1 || trade.entryPrice * 0.005;

  return {
    id: generateAnnotationId(trade.id, 'zone'),
    startPoint: {
      time: trade.entryTime,
      price: maxPrice + margin,
    },
    endPoint: {
      time: trade.exitTime,
      price: minPrice - margin,
    },
    color: isProfitable ? TRADE_COLORS.profitLine : TRADE_COLORS.lossLine,
    fillColor: isProfitable ? TRADE_COLORS.profitZone : TRADE_COLORS.lossZone,
    lineWidth: 0,
  };
}

/**
 * Convierte una lista de trades a anotaciones compatibles con fyGraphr.
 *
 * NOTA IMPORTANTE: Esta función genera líneas horizontales + diagonales + textos
 * porque los marcadores nativos de Lightweight Charts v5 están deshabilitados
 * en fyGraphr (ver TradingChart.tsx línea 437-443).
 *
 * @param trades - Lista de trades a convertir
 * @param options - Opciones de visualización
 * @returns Objeto Annotations compatible con useAnnotations
 */
export function convertTradesToAnnotations(
  trades: Trade[],
  options: Partial<TradeDisplayOptions> = {}
): Annotations {
  const displayOptions: TradeDisplayOptions = {
    ...DEFAULT_DISPLAY_OPTIONS,
    ...options,
  };

  const annotations: Annotations = {
    lines: [],
    markers: [], // Vacío - marcadores deshabilitados en LW Charts v5
    rectangles: [],
    texts: [],
  };

  const totalTrades = trades.length;

  for (const trade of trades) {
    // Agregar líneas diagonales de conexión entrada-salida
    const lines = createTradeLines(trade, displayOptions);
    annotations.lines.push(...lines);

    // Agregar etiquetas de texto (solo si hay pocos trades)
    const texts = createTradeLabels(trade, displayOptions, totalTrades);
    annotations.texts.push(...texts);

    // Agregar zona resaltada (solo si hay pocos trades)
    if (totalTrades <= 30) {
      const zone = createTradeZone(trade, displayOptions);
      if (zone) {
        annotations.rectangles.push(zone);
      }
    }
  }

  return annotations;
}

/**
 * Filtra trades por rango de tiempo visible en el gráfico
 */
export function filterTradesByTimeRange(
  trades: Trade[],
  fromTime: Time,
  toTime: Time
): Trade[] {
  const from = fromTime as number;
  const to = toTime as number;

  return trades.filter((trade) => {
    const entryTime = trade.entryTime as number;
    const exitTime = trade.exitTime as number;

    // Incluir trade si alguna parte está visible en el rango
    return (
      (entryTime >= from && entryTime <= to) ||
      (exitTime >= from && exitTime <= to) ||
      (entryTime <= from && exitTime >= to)
    );
  });
}

/**
 * Agrupa trades por tipo para estadísticas
 */
export function groupTradesByType(trades: Trade[]): {
  long: Trade[];
  short: Trade[];
  profitable: Trade[];
  losing: Trade[];
} {
  return {
    long: trades.filter((t) => t.positionType === 'LONG'),
    short: trades.filter((t) => t.positionType === 'SHORT'),
    profitable: trades.filter((t) => t.pnl > 0),
    losing: trades.filter((t) => t.pnl <= 0),
  };
}

/**
 * Calcula estadísticas de una lista de trades
 */
export function calculateTradeStats(trades: Trade[]) {
  const totalTrades = trades.length;

  if (totalTrades === 0) {
    return {
      totalTrades: 0,
      longTrades: 0,
      shortTrades: 0,
      profitableTrades: 0,
      losingTrades: 0,
      winRate: 0,
      totalPnl: 0,
      avgPnl: 0,
      avgReturnPct: 0,
    };
  }

  const groups = groupTradesByType(trades);
  const totalPnl = trades.reduce((sum, t) => sum + t.pnl, 0);
  const totalReturnPct = trades.reduce((sum, t) => sum + t.returnPct, 0);

  return {
    totalTrades,
    longTrades: groups.long.length,
    shortTrades: groups.short.length,
    profitableTrades: groups.profitable.length,
    losingTrades: groups.losing.length,
    winRate: (groups.profitable.length / totalTrades) * 100,
    totalPnl,
    avgPnl: totalPnl / totalTrades,
    avgReturnPct: totalReturnPct / totalTrades,
  };
}
