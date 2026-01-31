/**
 * Hook para ejecutar y monitorear backtests
 *
 * Permite iniciar backtests, monitorear progreso y obtener resultados.
 */

import { useState, useCallback, useRef, useEffect } from 'react';
import {
  getAvailableStrategies,
  startBacktest,
  getBacktestStatus,
  cancelBacktest,
  listBacktests,
  type StrategyDefinition,
  type BacktestRequest,
  type JobStatus,
  type BacktestResult,
  type BacktestTrade,
  type BacktestMetrics,
} from './apiClient';

// Re-export types for convenience
export type { StrategyDefinition, BacktestRequest, BacktestResult, BacktestTrade, BacktestMetrics };

export interface UseBacktestOptions {
  /** Intervalo de polling en ms (default: 1000) */
  pollingInterval?: number;
  /** Auto-cargar estrategias al montar */
  autoLoadStrategies?: boolean;
}

export interface UseBacktestReturn {
  /** Estrategias disponibles */
  strategies: StrategyDefinition[];
  /** Jobs de backtest recientes */
  jobs: JobStatus[];
  /** Job actualmente en ejecucion */
  currentJob: JobStatus | null;
  /** Resultado del ultimo backtest completado */
  result: BacktestResult | null;
  /** Si esta cargando algo */
  isLoading: boolean;
  /** Si hay un backtest en progreso */
  isRunning: boolean;
  /** Error actual */
  error: string | null;
  /** Carga las estrategias disponibles */
  loadStrategies: () => Promise<void>;
  /** Inicia un backtest */
  runBacktest: (request: BacktestRequest) => Promise<string>;
  /** Cancela el backtest actual */
  cancel: () => Promise<boolean>;
  /** Recarga la lista de jobs */
  refreshJobs: () => Promise<void>;
  /** Limpia el resultado actual */
  clearResult: () => void;
}

export function useBacktest(options: UseBacktestOptions = {}): UseBacktestReturn {
  const { pollingInterval = 1000, autoLoadStrategies = true } = options;

  const [strategies, setStrategies] = useState<StrategyDefinition[]>([]);
  const [jobs, setJobs] = useState<JobStatus[]>([]);
  const [currentJob, setCurrentJob] = useState<JobStatus | null>(null);
  const [result, setResult] = useState<BacktestResult | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pollingRef = useRef<NodeJS.Timeout | null>(null);
  const currentJobIdRef = useRef<string | null>(null);

  /**
   * Carga las estrategias disponibles
   */
  const loadStrategies = useCallback(async () => {
    try {
      setIsLoading(true);
      setError(null);
      const data = await getAvailableStrategies();
      setStrategies(data);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Error loading strategies';
      setError(message);
      console.error('Error loading strategies:', err);
    } finally {
      setIsLoading(false);
    }
  }, []);

  /**
   * Recarga la lista de jobs
   */
  const refreshJobs = useCallback(async () => {
    try {
      const data = await listBacktests();
      setJobs(data);
    } catch (err) {
      console.error('Error loading jobs:', err);
    }
  }, []);

  /**
   * Detiene el polling
   */
  const stopPolling = useCallback(() => {
    if (pollingRef.current) {
      clearInterval(pollingRef.current);
      pollingRef.current = null;
    }
  }, []);

  /**
   * Inicia polling para monitorear un job
   */
  const startPolling = useCallback(
    (jobId: string) => {
      stopPolling();

      const poll = async () => {
        try {
          const status = await getBacktestStatus(jobId);
          setCurrentJob(status);

          if (status.status === 'completed') {
            stopPolling();
            // Extraer resultado
            if (status.result?.success && status.result.data) {
              setResult(status.result.data as unknown as BacktestResult);
            }
            refreshJobs();
          } else if (status.status === 'failed' || status.status === 'cancelled') {
            stopPolling();
            if (status.result?.error) {
              setError(status.result.error);
            }
            refreshJobs();
          }
        } catch (err) {
          console.error('Error polling job status:', err);
          stopPolling();
          setError(err instanceof Error ? err.message : 'Error polling status');
        }
      };

      // Poll inmediatamente y luego en intervalos
      poll();
      pollingRef.current = setInterval(poll, pollingInterval);
    },
    [pollingInterval, stopPolling, refreshJobs]
  );

  /**
   * Inicia un backtest
   */
  const runBacktest = useCallback(
    async (request: BacktestRequest): Promise<string> => {
      try {
        setError(null);
        setResult(null);
        setIsLoading(true);

        const response = await startBacktest(request);
        currentJobIdRef.current = response.job_id;

        // Iniciar polling
        startPolling(response.job_id);

        return response.job_id;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Error starting backtest';
        setError(message);
        throw err;
      } finally {
        setIsLoading(false);
      }
    },
    [startPolling]
  );

  /**
   * Cancela el backtest actual
   */
  const cancel = useCallback(async (): Promise<boolean> => {
    if (!currentJobIdRef.current) return false;

    try {
      const result = await cancelBacktest(currentJobIdRef.current);
      if (result.cancelled) {
        stopPolling();
        currentJobIdRef.current = null;
        refreshJobs();
      }
      return result.cancelled;
    } catch (err) {
      console.error('Error cancelling backtest:', err);
      return false;
    }
  }, [stopPolling, refreshJobs]);

  /**
   * Limpia el resultado actual
   */
  const clearResult = useCallback(() => {
    setResult(null);
    setCurrentJob(null);
    setError(null);
  }, []);

  // Auto-cargar estrategias
  useEffect(() => {
    if (autoLoadStrategies) {
      loadStrategies();
    }
  }, [autoLoadStrategies, loadStrategies]);

  // Cleanup al desmontar
  useEffect(() => {
    return () => {
      stopPolling();
    };
  }, [stopPolling]);

  const isRunning =
    currentJob?.status === 'running' || currentJob?.status === 'queued';

  return {
    strategies,
    jobs,
    currentJob,
    result,
    isLoading,
    isRunning,
    error,
    loadStrategies,
    runBacktest,
    cancel,
    refreshJobs,
    clearResult,
  };
}
