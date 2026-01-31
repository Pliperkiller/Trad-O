/**
 * Hook para ejecutar y monitorear optimizaciones de parametros
 *
 * Permite iniciar optimizaciones, monitorear progreso y obtener mejores parametros.
 */

import { useState, useCallback, useRef, useEffect } from 'react';
import {
  startOptimization,
  getOptimizationStatus,
  cancelOptimization,
  listOptimizations,
  type OptimizationRequest,
  type OptimizationParameterRange,
  type JobStatus,
  type OptimizationResult,
  type OptimizationResultEntry,
} from './apiClient';

// Re-export types
export type { OptimizationRequest, OptimizationParameterRange, OptimizationResult, OptimizationResultEntry };

export type OptimizationMethod = 'grid' | 'random' | 'bayesian' | 'genetic' | 'walk_forward';

export const OPTIMIZATION_METHODS: { value: OptimizationMethod; label: string; description: string }[] = [
  { value: 'grid', label: 'Grid Search', description: 'Busqueda exhaustiva en todas las combinaciones' },
  { value: 'random', label: 'Random Search', description: 'Muestreo aleatorio del espacio de parametros' },
  { value: 'bayesian', label: 'Bayesian', description: 'Optimizacion bayesiana con procesos gaussianos' },
  { value: 'genetic', label: 'Genetic Algorithm', description: 'Algoritmo evolutivo para buscar optimos' },
  { value: 'walk_forward', label: 'Walk-Forward', description: 'Validacion robusta con splits secuenciales train/test' },
];

export const OBJECTIVE_METRICS: { value: string; label: string; description?: string }[] = [
  // Metricas clasicas
  { value: 'sharpe_ratio', label: 'Sharpe Ratio', description: 'Retorno ajustado por riesgo' },
  { value: 'total_return_pct', label: 'Retorno Total', description: 'Retorno porcentual total' },
  { value: 'profit_factor', label: 'Profit Factor', description: 'Ganancias brutas / Perdidas brutas' },
  { value: 'win_rate_pct', label: 'Win Rate', description: 'Porcentaje de trades ganadores' },
  { value: 'max_drawdown_pct', label: 'Max Drawdown (minimizar)', description: 'Caida maxima desde el pico' },
  { value: 'sortino_ratio', label: 'Sortino Ratio', description: 'Sharpe con solo downside risk' },
  { value: 'calmar_ratio', label: 'Calmar Ratio', description: 'CAGR / Max Drawdown' },
  { value: 'omega_ratio', label: 'Omega Ratio', description: 'Ganancias vs perdidas sobre threshold' },
  { value: 'recovery_factor', label: 'Recovery Factor', description: 'Ganancia neta / Max Drawdown' },

  // Metricas especializadas para Mean Reversion
  { value: 'adjusted_profit_factor', label: 'Adjusted Profit Factor (MR)', description: 'PF ajustado por frecuencia de trades' },
  { value: 'expectancy_per_trade', label: 'Expectancy per Trade (MR)', description: 'Ganancia esperada por operacion' },
  { value: 'omega_ratio_zero', label: 'Omega Ratio th=0 (MR)', description: 'Omega sin threshold, ideal para mean reversion' },
  { value: 'mean_reversion_score', label: 'Mean Reversion Score', description: 'Score compuesto optimizado para MR' },
  { value: 'mean_reversion_optimization_target', label: 'MR Optimization Target', description: 'Target combinado con hard filters para MR' },

  // MRQS - Metrica compuesta para Bitcoin Futuros
  { value: 'mrqs', label: 'MRQS (BTC Futuros)', description: 'Mean Reversion Quality Score - optimizado para crypto futuros 4H' },

  // Metricas especializadas para Trend Following
  { value: 'trend_following_optimization_target', label: 'TF Optimization Target', description: 'Target combinado para trend following: SQN + Calmar + R-Exp + R:R' },
  { value: 'tfqs', label: 'TFQS (Trend Following)', description: 'Trend Following Quality Score - optimizado para estrategias tendenciales' },

  // Metricas compuestas avanzadas
  { value: 'sqn', label: 'SQN (Van Tharp)', description: 'System Quality Number - mide consistencia del sistema' },
  { value: 'ulcer_performance_index', label: 'UPI (Martin Ratio)', description: 'Retorno ajustado por Ulcer Index - penaliza drawdowns prolongados' },
  { value: 'r_expectancy', label: 'R-Expectancy', description: 'Expectativa en R-Multiples - ganancia esperada por unidad de riesgo' },
  { value: 'lake_ratio', label: 'Lake Ratio', description: 'Ratio de area bajo water (drawdown) vs equity total' },
  { value: 'gain_to_pain_ratio', label: 'Gain to Pain Ratio', description: 'Suma de ganancias / Suma de perdidas' },
  { value: 'weighted_composite_score', label: 'Composite Score', description: 'Score ponderado: SQN, UPI, Sortino, PF, WinRate, RF' },

  // MRTC - Metrica para estrategias con TP parcial y trailing stop
  { value: 'mrtc_optimizer', label: 'MRTC Optimizer', description: 'Optimizado para TP parcial + trailing stop: Sortino, DD, PF, Trailing Eff, WR, Consistency' },
];

export interface UseOptimizationOptions {
  /** Intervalo de polling en ms (default: 2000) */
  pollingInterval?: number;
}

export interface UseOptimizationReturn {
  /** Jobs de optimizacion recientes */
  jobs: JobStatus[];
  /** Job actualmente en ejecucion */
  currentJob: JobStatus | null;
  /** Resultado de la ultima optimizacion completada */
  result: OptimizationResult | null;
  /** Si esta cargando algo */
  isLoading: boolean;
  /** Si hay una optimizacion en progreso */
  isRunning: boolean;
  /** Error actual */
  error: string | null;
  /** Inicia una optimizacion */
  runOptimization: (request: OptimizationRequest) => Promise<string>;
  /** Cancela la optimizacion actual */
  cancel: () => Promise<boolean>;
  /** Recarga la lista de jobs */
  refreshJobs: () => Promise<void>;
  /** Limpia el resultado actual */
  clearResult: () => void;
}

export function useOptimization(options: UseOptimizationOptions = {}): UseOptimizationReturn {
  const { pollingInterval = 2000 } = options;

  const [jobs, setJobs] = useState<JobStatus[]>([]);
  const [currentJob, setCurrentJob] = useState<JobStatus | null>(null);
  const [result, setResult] = useState<OptimizationResult | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pollingRef = useRef<NodeJS.Timeout | null>(null);
  const currentJobIdRef = useRef<string | null>(null);

  /**
   * Recarga la lista de jobs
   */
  const refreshJobs = useCallback(async () => {
    try {
      const data = await listOptimizations();
      setJobs(data);
    } catch (err) {
      console.error('Error loading optimization jobs:', err);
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
          const status = await getOptimizationStatus(jobId);
          setCurrentJob(status);

          if (status.status === 'completed') {
            stopPolling();
            // Extraer resultado
            if (status.result?.success && status.result.data) {
              setResult(status.result.data as unknown as OptimizationResult);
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
          console.error('Error polling optimization status:', err);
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
   * Inicia una optimizacion
   */
  const runOptimization = useCallback(
    async (request: OptimizationRequest): Promise<string> => {
      try {
        setError(null);
        setResult(null);
        setIsLoading(true);

        const response = await startOptimization(request);
        currentJobIdRef.current = response.job_id;

        // Iniciar polling
        startPolling(response.job_id);

        return response.job_id;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Error starting optimization';
        setError(message);
        throw err;
      } finally {
        setIsLoading(false);
      }
    },
    [startPolling]
  );

  /**
   * Cancela la optimizacion actual
   */
  const cancel = useCallback(async (): Promise<boolean> => {
    const jobId = currentJobIdRef.current;
    if (!jobId) {
      console.warn('No job to cancel');
      return false;
    }

    try {
      console.log('Cancelling job:', jobId);
      const result = await cancelOptimization(jobId);
      console.log('Cancel result:', result);

      // Siempre limpiar el estado despues de intentar cancelar
      stopPolling();
      currentJobIdRef.current = null;
      setCurrentJob(null);
      setIsLoading(false);
      refreshJobs();

      return result.cancelled;
    } catch (err) {
      console.error('Error cancelling optimization:', err);
      // Aun asi limpiar el estado para permitir iniciar una nueva
      stopPolling();
      currentJobIdRef.current = null;
      setCurrentJob(null);
      setIsLoading(false);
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

  // Cleanup al desmontar
  useEffect(() => {
    return () => {
      stopPolling();
    };
  }, [stopPolling]);

  const isRunning =
    currentJob?.status === 'running' || currentJob?.status === 'queued';

  return {
    jobs,
    currentJob,
    result,
    isLoading,
    isRunning,
    error,
    runOptimization,
    cancel,
    refreshJobs,
    clearResult,
  };
}
