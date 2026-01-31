import { useState, useCallback, useEffect, useRef, useMemo } from 'react';
import type { Time } from 'lightweight-charts';
import type {
  Trade,
  TradesResponse,
  TradeApiResponse,
  PerformanceMetrics,
  TradeDisplayOptions,
  StrategyInfo,
  TradeStats,
} from './types';
import { DEFAULT_DISPLAY_OPTIONS } from './types';
import {
  convertTradesToAnnotations,
  filterTradesByTimeRange,
  calculateTradeStats,
} from './tradeConverter';
import type { Annotations } from '../../types/annotations';

/**
 * Resultado del hook useTrades
 */
interface UseTrades {
  // Estado
  trades: Trade[];
  isLoading: boolean;
  error: string | null;
  performance: PerformanceMetrics | null;
  displayOptions: TradeDisplayOptions;
  strategies: StrategyInfo[];
  selectedStrategy: string | null;

  // Annotations generadas (listas para usar con setAnnotations)
  tradeAnnotations: Annotations;

  // Estadísticas
  stats: TradeStats;

  // Acciones
  fetchStrategies: () => Promise<void>;
  fetchTrades: (strategyId: string) => Promise<void>;
  fetchPerformance: (strategyId: string) => Promise<void>;
  setDisplayOptions: (options: Partial<TradeDisplayOptions>) => void;
  setSelectedStrategy: (strategyId: string | null) => void;
  clearTrades: () => void;

  // Filtrado
  filterByTimeRange: (fromTime: Time, toTime: Time) => Trade[];
}

/**
 * Opciones de configuración del hook
 */
interface UseTradesOptions {
  apiBaseUrl?: string;
  autoFetchStrategies?: boolean;
}

// Detectar automáticamente la URL del backend
function getDefaultApiUrl(): string {
  if (typeof window === 'undefined') {
    return 'http://localhost:8000';
  }
  const hostname = window.location.hostname;
  if (hostname === 'localhost' || hostname === '127.0.0.1') {
    return 'http://localhost:8000';
  }
  return `http://${hostname}:8000`;
}

const DEFAULT_API_URL = getDefaultApiUrl();

/**
 * Transforma la respuesta de la API al formato interno
 */
function transformApiTrade(apiTrade: TradeApiResponse): Trade {
  // Convertir ISO string a Unix timestamp (segundos)
  const entryDate = new Date(apiTrade.entry_time);
  const exitDate = new Date(apiTrade.exit_time);

  return {
    id: apiTrade.id,
    entryTime: Math.floor(entryDate.getTime() / 1000) as Time,
    exitTime: Math.floor(exitDate.getTime() / 1000) as Time,
    entryPrice: apiTrade.entry_price,
    exitPrice: apiTrade.exit_price,
    quantity: apiTrade.quantity,
    positionType: apiTrade.position_type as 'LONG' | 'SHORT',
    pnl: apiTrade.pnl,
    returnPct: apiTrade.return_pct,
    reason: apiTrade.reason,
  };
}

/**
 * Hook para gestionar trades desde la API de Trad-loop
 *
 * @example
 * ```tsx
 * const {
 *   trades,
 *   tradeAnnotations,
 *   fetchTrades,
 *   isLoading,
 *   stats
 * } = useTrades({ apiBaseUrl: 'http://localhost:8000' });
 *
 * // Cargar trades
 * await fetchTrades('mi-estrategia');
 *
 * // Usar anotaciones
 * setAnnotations(prev => ({
 *   ...prev,
 *   lines: [...prev.lines, ...tradeAnnotations.lines],
 * }));
 * ```
 */
export function useTrades(options: UseTradesOptions = {}): UseTrades {
  const { apiBaseUrl = DEFAULT_API_URL, autoFetchStrategies = false } = options;

  // Estado principal
  const [trades, setTrades] = useState<Trade[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [performance, setPerformance] = useState<PerformanceMetrics | null>(null);
  const [displayOptions, setDisplayOptionsState] = useState<TradeDisplayOptions>(
    DEFAULT_DISPLAY_OPTIONS
  );
  const [strategies, setStrategies] = useState<StrategyInfo[]>([]);
  const [selectedStrategy, setSelectedStrategy] = useState<string | null>(null);

  // Ref para evitar llamadas duplicadas
  const fetchingRef = useRef(false);

  // Convertir trades a anotaciones (memoizado)
  const tradeAnnotations = useMemo(
    () => convertTradesToAnnotations(trades, displayOptions),
    [trades, displayOptions]
  );

  // Calcular estadísticas (memoizado)
  const stats = useMemo(() => calculateTradeStats(trades), [trades]);

  /**
   * Fetch lista de estrategias disponibles
   * Primero intenta /api/v1/strategies (con trades), si está vacío usa /api/v1/strategies/available
   */
  const fetchStrategies = useCallback(async (): Promise<void> => {
    try {
      // Primero intentar obtener estrategias con trades
      const response = await fetch(`${apiBaseUrl}/api/v1/strategies`);

      if (response.ok) {
        const data = await response.json();

        if (data.strategies && data.strategies.length > 0) {
          const strategiesList: StrategyInfo[] = data.strategies.map(
            (s: {
              id: string;
              name: string;
              symbol: string;
              timeframe: string;
              total_trades: number;
              is_active: boolean;
            }) => ({
              id: s.id,
              name: s.name,
              symbol: s.symbol || '-',
              timeframe: s.timeframe || '-',
              totalTrades: s.total_trades || 0,
              isActive: s.is_active || false,
            })
          );
          setStrategies(strategiesList);
          return;
        }
      }

      // Si no hay estrategias con trades, obtener las disponibles para backtest
      const availableResponse = await fetch(`${apiBaseUrl}/api/v1/strategies/available`);

      if (!availableResponse.ok) {
        throw new Error(`Error fetching available strategies: ${availableResponse.statusText}`);
      }

      const availableData = await availableResponse.json();

      const strategiesList: StrategyInfo[] = availableData.map(
        (s: {
          id: string;
          name: string;
          description?: string;
        }) => ({
          id: s.id,
          name: s.name,
          symbol: '-',
          timeframe: '-',
          totalTrades: 0,
          isActive: true,
        })
      );

      setStrategies(strategiesList);
    } catch (err) {
      console.error('Error fetching strategies:', err);
      // No setear error aquí para no bloquear la UI
    }
  }, [apiBaseUrl]);

  /**
   * Fetch trades de una estrategia
   */
  const fetchTrades = useCallback(
    async (strategyId: string): Promise<void> => {
      if (fetchingRef.current) return;
      fetchingRef.current = true;

      setIsLoading(true);
      setError(null);
      setSelectedStrategy(strategyId);

      try {
        const response = await fetch(`${apiBaseUrl}/api/v1/trades/${strategyId}`);

        if (!response.ok) {
          const errorData = await response.json().catch(() => ({}));
          throw new Error(
            errorData.detail || `Error fetching trades: ${response.statusText}`
          );
        }

        const data: TradesResponse = await response.json();
        const transformedTrades = data.trades.map(transformApiTrade);

        // Ordenar por tiempo de entrada
        transformedTrades.sort(
          (a, b) => (a.entryTime as number) - (b.entryTime as number)
        );

        setTrades(transformedTrades);
      } catch (err) {
        const message =
          err instanceof Error ? err.message : 'Error desconocido al cargar trades';
        setError(message);
        console.error('Error fetching trades:', err);
      } finally {
        setIsLoading(false);
        fetchingRef.current = false;
      }
    },
    [apiBaseUrl]
  );

  /**
   * Fetch métricas de performance
   */
  const fetchPerformance = useCallback(
    async (strategyId: string): Promise<void> => {
      try {
        const response = await fetch(`${apiBaseUrl}/api/v1/performance/${strategyId}`);

        if (!response.ok) {
          // No lanzar error, simplemente no mostrar métricas
          setPerformance(null);
          return;
        }

        const data = await response.json();

        setPerformance({
          totalTrades: data.total_trades,
          winningTrades: data.winning_trades,
          losingTrades: data.losing_trades,
          winRate: data.win_rate,
          profitFactor: data.profit_factor,
          totalReturnPct: data.total_return_pct,
          maxDrawdownPct: data.max_drawdown_pct,
          finalCapital: data.final_capital,
          avgWin: data.avg_win,
          avgLoss: data.avg_loss,
          sharpeRatio: data.sharpe_ratio,
        });
      } catch (err) {
        console.error('Error fetching performance:', err);
        setPerformance(null);
      }
    },
    [apiBaseUrl]
  );

  /**
   * Actualizar opciones de visualización
   */
  const setDisplayOptions = useCallback(
    (newOptions: Partial<TradeDisplayOptions>) => {
      setDisplayOptionsState((prev) => ({
        ...prev,
        ...newOptions,
      }));
    },
    []
  );

  /**
   * Limpiar todos los trades
   */
  const clearTrades = useCallback(() => {
    setTrades([]);
    setPerformance(null);
    setError(null);
    setSelectedStrategy(null);
  }, []);

  /**
   * Filtrar trades por rango de tiempo
   */
  const filterByTimeRange = useCallback(
    (fromTime: Time, toTime: Time): Trade[] => {
      return filterTradesByTimeRange(trades, fromTime, toTime);
    },
    [trades]
  );

  // Auto-fetch estrategias al montar
  useEffect(() => {
    if (autoFetchStrategies) {
      fetchStrategies();
    }
  }, [autoFetchStrategies, fetchStrategies]);

  return {
    trades,
    isLoading,
    error,
    performance,
    displayOptions,
    strategies,
    selectedStrategy,
    tradeAnnotations,
    stats,
    fetchStrategies,
    fetchTrades,
    fetchPerformance,
    setDisplayOptions,
    setSelectedStrategy,
    clearTrades,
    filterByTimeRange,
  };
}
