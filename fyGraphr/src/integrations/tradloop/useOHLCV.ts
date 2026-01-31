import { useState, useCallback, useRef } from 'react';
import type { Time } from 'lightweight-charts';
import { getOHLCV, type OHLCVResponse, type OHLCVCandle } from './apiClient';
import type { CandleData, VolumeData } from '../../types/ohlcv';

/**
 * Datos OHLCV convertidos para uso en el chart
 */
interface OHLCVData {
  /** Velas para mostrar en el chart (sin warmup) */
  candles: CandleData[];
  /** Volumen para mostrar en el chart (sin warmup) */
  volume: VolumeData[];
  /** Todos los datos crudos incluyendo warmup (para cálculo de indicadores) */
  raw: OHLCVCandle[];
  /** Todos los candles incluyendo warmup (para cálculo de indicadores) */
  allCandles: CandleData[];
  /** Todo el volumen incluyendo warmup (para cálculo de indicadores) */
  allVolume: VolumeData[];
  symbol: string;
  timeframe: string;
  exchange: string;
  /** Número total de velas (incluyendo warmup) */
  count: number;
  /** Número de velas de warmup al inicio */
  warmupCount: number;
}

/**
 * Estado del hook useOHLCV
 */
interface UseOHLCVState {
  data: OHLCVData | null;
  isLoading: boolean;
  error: string | null;
  lastFetchParams: FetchOHLCVParams | null;
}

/**
 * Parametros para cargar OHLCV
 */
export interface FetchOHLCVParams {
  exchange: string;
  symbol: string;
  timeframe: string;
  startDate: Date;
  endDate: Date;
}

/**
 * Acciones del hook
 */
interface UseOHLCVActions {
  fetchOHLCV: (params: FetchOHLCVParams) => Promise<OHLCVData | null>;
  clearData: () => void;
}

type UseOHLCVReturn = UseOHLCVState & UseOHLCVActions;

/**
 * Convierte timestamp ISO a Unix timestamp (segundos) como Time
 */
function isoToUnixTime(isoString: string): Time {
  return Math.floor(new Date(isoString).getTime() / 1000) as Time;
}

/**
 * Convierte datos crudos de la API a formato de CandleData para Lightweight Charts
 */
function convertToCandleData(candles: OHLCVCandle[]): CandleData[] {
  return candles.map((c) => ({
    time: isoToUnixTime(c.timestamp),
    open: c.open,
    high: c.high,
    low: c.low,
    close: c.close,
  }));
}

/**
 * Convierte datos crudos de la API a formato de VolumeData para Lightweight Charts
 */
function convertToVolumeData(
  candles: OHLCVCandle[],
  upColor = 'rgba(38, 166, 154, 0.5)',
  downColor = 'rgba(239, 83, 80, 0.5)'
): VolumeData[] {
  return candles.map((c) => ({
    time: isoToUnixTime(c.timestamp),
    value: c.volume,
    color: c.close >= c.open ? upColor : downColor,
  }));
}

/**
 * Hook para cargar datos OHLCV desde Trad-loop API
 *
 * @example
 * ```tsx
 * const { data, isLoading, fetchOHLCV } = useOHLCV();
 *
 * // Cargar datos
 * await fetchOHLCV({
 *   exchange: 'binance',
 *   symbol: 'BTC/USDT',
 *   timeframe: '1h',
 *   startDate: new Date('2024-01-01'),
 *   endDate: new Date('2024-01-31'),
 * });
 *
 * // Usar datos en el chart
 * if (data) {
 *   chartRef.current?.setCandleData(data.candles);
 *   chartRef.current?.setVolumeData(data.volume);
 * }
 * ```
 */
export function useOHLCV(): UseOHLCVReturn {
  const [data, setData] = useState<OHLCVData | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFetchParams, setLastFetchParams] = useState<FetchOHLCVParams | null>(null);

  // Ref para evitar llamadas duplicadas
  const fetchingRef = useRef(false);

  /**
   * Cargar datos OHLCV
   */
  const fetchOHLCV = useCallback(
    async (params: FetchOHLCVParams): Promise<OHLCVData | null> => {
      if (fetchingRef.current) {
        console.log('Fetch already in progress, skipping...');
        return null;
      }

      fetchingRef.current = true;
      setIsLoading(true);
      setError(null);
      setLastFetchParams(params);

      try {
        const response: OHLCVResponse = await getOHLCV({
          exchange: params.exchange,
          symbol: params.symbol,
          timeframe: params.timeframe,
          start: params.startDate.toISOString(),
          end: params.endDate.toISOString(),
        });

        const warmupCount = response.warmup_count || 0;
        const allCandles = convertToCandleData(response.data);
        const allVolume = convertToVolumeData(response.data);

        // Datos para mostrar (sin warmup)
        const displayCandles = allCandles.slice(warmupCount);
        const displayVolume = allVolume.slice(warmupCount);
        const displayRaw = response.data.slice(warmupCount);

        const ohlcvData: OHLCVData = {
          candles: displayCandles,
          volume: displayVolume,
          raw: displayRaw,
          allCandles: allCandles,
          allVolume: allVolume,
          symbol: response.symbol,
          timeframe: response.timeframe,
          exchange: response.exchange,
          count: response.count,
          warmupCount: warmupCount,
        };

        setData(ohlcvData);
        return ohlcvData;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Error al cargar datos OHLCV';
        setError(message);
        console.error('Error fetching OHLCV:', err);
        return null;
      } finally {
        setIsLoading(false);
        fetchingRef.current = false;
      }
    },
    []
  );

  /**
   * Limpiar datos
   */
  const clearData = useCallback(() => {
    setData(null);
    setError(null);
    setLastFetchParams(null);
  }, []);

  return {
    data,
    isLoading,
    error,
    lastFetchParams,
    fetchOHLCV,
    clearData,
  };
}

/**
 * Utilidad para determinar si la fecha final es "hoy" (para modo live)
 */
export function isEndDateToday(endDate: Date): boolean {
  const today = new Date();
  return (
    endDate.getFullYear() === today.getFullYear() &&
    endDate.getMonth() === today.getMonth() &&
    endDate.getDate() === today.getDate()
  );
}

/**
 * Utilidad para calcular fecha de inicio basada en timeframe
 * Por ejemplo, para 1h con 500 velas, retrocede 500 horas
 */
export function calculateStartDate(
  endDate: Date,
  timeframe: string,
  candleCount: number = 500
): Date {
  const msPerCandle: Record<string, number> = {
    '1m': 60 * 1000,
    '5m': 5 * 60 * 1000,
    '15m': 15 * 60 * 1000,
    '30m': 30 * 60 * 1000,
    '1h': 60 * 60 * 1000,
    '2h': 2 * 60 * 60 * 1000,
    '4h': 4 * 60 * 60 * 1000,
    '6h': 6 * 60 * 60 * 1000,
    '12h': 12 * 60 * 60 * 1000,
    '1d': 24 * 60 * 60 * 1000,
    '3d': 3 * 24 * 60 * 60 * 1000,
    '1w': 7 * 24 * 60 * 60 * 1000,
    '1M': 30 * 24 * 60 * 60 * 1000,
  };

  const ms = msPerCandle[timeframe] || msPerCandle['1h'];
  return new Date(endDate.getTime() - ms * candleCount);
}
