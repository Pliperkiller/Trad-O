/**
 * Panel de Backtest
 *
 * Permite seleccionar una estrategia, configurar parametros y ejecutar backtests.
 */

import { useState, useCallback, useEffect, useMemo } from 'react';
import { useBacktest, type BacktestTrade, type OHLCVCandle } from '../../integrations/tradloop';
import type { OHLCVData } from '../../types/ohlcv';
import styles from './StrategyControl.module.css';

export interface BacktestPanelProps {
  exchange: string;
  symbol: string;
  timeframe: string;
  startDate: string;
  endDate: string;
  onTradesLoaded?: (trades: BacktestTrade[]) => void;
  /** Estrategia preseleccionada (desde optimización) */
  preselectedStrategy?: string;
  /** Parámetros preconfigurados (desde optimización) */
  preselectedParams?: Record<string, number>;
  /** Callback para restablecer el backtest (limpiar trades y marcas) */
  onResetBacktest?: () => void;
  /** Datos OHLCV locales (para backtest con CSV importado) */
  localOHLCVData?: OHLCVData[] | null;
  /** Indica si los datos actuales son locales */
  isLocalData?: boolean;
}

export function BacktestPanel({
  exchange,
  symbol,
  timeframe,
  startDate,
  endDate,
  onTradesLoaded,
  preselectedStrategy,
  preselectedParams,
  onResetBacktest,
  localOHLCVData,
  isLocalData,
}: BacktestPanelProps) {
  const {
    strategies,
    currentJob,
    result,
    isLoading,
    isRunning,
    error,
    runBacktest,
    cancel,
    clearResult,
  } = useBacktest();

  const [selectedStrategy, setSelectedStrategy] = useState<string>('');
  const [initialCapital, setInitialCapital] = useState(10000);
  const [makerFee, setMakerFee] = useState(0.1);
  const [takerFee, setTakerFee] = useState(0.1);
  const [parameters, setParameters] = useState<Record<string, number | string | boolean>>({});

  // Obtener estrategia seleccionada
  const strategy = useMemo(
    () => strategies.find((s) => s.id === selectedStrategy),
    [strategies, selectedStrategy]
  );

  // Actualizar parametros cuando cambia la estrategia (solo si no hay preseleccionados)
  useEffect(() => {
    if (strategy) {
      const defaultParams: Record<string, number | string | boolean> = {};
      for (const param of strategy.parameters) {
        defaultParams[param.name] = param.default;
      }
      // Solo aplicar defaults si NO hay parámetros preseleccionados pendientes
      // o si la estrategia preseleccionada es diferente
      if (!preselectedParams || preselectedStrategy !== selectedStrategy) {
        setParameters(defaultParams);
      }
    }
  }, [strategy, preselectedParams, preselectedStrategy, selectedStrategy]);

  // Aplicar estrategia y parámetros preseleccionados (desde optimización)
  useEffect(() => {
    if (preselectedStrategy && preselectedStrategy !== selectedStrategy) {
      setSelectedStrategy(preselectedStrategy);
    }
  }, [preselectedStrategy, selectedStrategy]);

  // Aplicar parámetros preseleccionados DESPUÉS de que la estrategia esté configurada
  useEffect(() => {
    if (preselectedParams && Object.keys(preselectedParams).length > 0 &&
        preselectedStrategy === selectedStrategy && strategy) {
      setParameters((prev) => ({
        ...prev,
        ...preselectedParams,
      }));
    }
  }, [preselectedParams, preselectedStrategy, selectedStrategy, strategy]);

  // Notificar trades cuando hay resultado
  useEffect(() => {
    if (result?.trades && onTradesLoaded) {
      onTradesLoaded(result.trades);
    }
  }, [result, onTradesLoaded]);

  // Número total de trades para mostrar botón de navegación
  const totalTrades = result?.trades?.length || 0;

  const handleParameterChange = useCallback((name: string, value: string) => {
    setParameters((prev) => ({
      ...prev,
      [name]: parseFloat(value) || value,
    }));
  }, []);

  // Convertir datos locales al formato esperado por el backend
  const convertToOHLCVCandle = useCallback((data: OHLCVData[]): OHLCVCandle[] => {
    return data.map(d => ({
      timestamp: typeof d.timestamp === 'number'
        ? new Date(d.timestamp * 1000).toISOString()
        : d.timestamp,
      open: d.open,
      high: d.high,
      low: d.low,
      close: d.close,
      volume: d.volume || 0,
    }));
  }, []);

  const handleRunBacktest = useCallback(async () => {
    if (!selectedStrategy || !symbol) return;

    // Si no hay exchange y no hay datos locales, no podemos ejecutar
    if (!exchange && !isLocalData) return;

    try {
      // Solo enviar datos OHLCV si son locales (CSV importado)
      // Para datos del exchange, el backend usa su caché
      const ohlcvData = isLocalData && localOHLCVData
        ? convertToOHLCVCandle(localOHLCVData)
        : undefined;

      await runBacktest({
        strategy_id: selectedStrategy,
        exchange: isLocalData ? 'local' : exchange,
        symbol,
        timeframe,
        start_date: startDate,
        end_date: endDate,
        initial_capital: initialCapital,
        maker_fee: makerFee,
        taker_fee: takerFee,
        parameters,
        ohlcv_data: ohlcvData,
      });
    } catch (err) {
      console.error('Error running backtest:', err);
    }
  }, [
    selectedStrategy,
    exchange,
    symbol,
    timeframe,
    startDate,
    endDate,
    initialCapital,
    makerFee,
    takerFee,
    parameters,
    runBacktest,
    isLocalData,
    localOHLCVData,
    convertToOHLCVCandle,
  ]);

  const handleCancel = useCallback(async () => {
    await cancel();
  }, [cancel]);

  // Verificar si se puede ejecutar
  // Con datos locales no se necesita exchange
  const canRun = selectedStrategy && symbol && startDate && endDate && !isRunning &&
    (isLocalData || exchange);

  // Formatear metricas
  const formatPercent = (value: number | null | undefined) => {
    if (value === null || value === undefined || isNaN(value)) return 'N/A';
    return `${(value * 100).toFixed(2)}%`;
  };
  const formatNumber = (value: number | null | undefined) => {
    if (value === null || value === undefined || isNaN(value)) return 'N/A';
    return value.toFixed(2);
  };

  return (
    <div>
      {/* Seleccion de estrategia */}
      <div className={styles.section}>
        <div className={styles.sectionTitle}>Estrategia</div>
        <div className={styles.formGroup}>
          <select
            className={styles.select}
            value={selectedStrategy}
            onChange={(e) => setSelectedStrategy(e.target.value)}
            disabled={isRunning}
          >
            <option value="">Seleccionar estrategia...</option>
            {strategies.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </div>
        {strategy && (
          <p style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 4 }}>
            {strategy.description}
          </p>
        )}
      </div>

      {/* Parametros de estrategia */}
      {strategy && strategy.parameters.length > 0 && (
        <div className={styles.section}>
          <div className={styles.sectionTitle}>Parametros</div>
          <div className={styles.parameterGrid}>
            {strategy.parameters.map((param) => (
              <div key={param.name} className={styles.parameterGroup}>
                <label className={styles.parameterLabel}>{param.name}</label>
                <input
                  type="number"
                  className={styles.parameterInput}
                  value={parameters[param.name] as number}
                  onChange={(e) => handleParameterChange(param.name, e.target.value)}
                  min={param.min_value}
                  max={param.max_value}
                  step={param.step || 1}
                  disabled={isRunning}
                />
                {param.description && (
                  <span className={styles.parameterDescription}>{param.description}</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Capital y comision */}
      <div className={styles.section}>
        <div className={styles.sectionTitle}>Configuracion</div>
        <div className={styles.parameterGrid}>
          <div className={styles.parameterGroup}>
            <label className={styles.parameterLabel}>Capital Inicial</label>
            <input
              type="number"
              className={styles.parameterInput}
              value={initialCapital}
              onChange={(e) => setInitialCapital(parseFloat(e.target.value))}
              min={100}
              step={100}
              disabled={isRunning}
            />
          </div>
          <div className={styles.parameterGroup}>
            <label className={styles.parameterLabel}>Maker Fee (%)</label>
            <input
              type="number"
              className={styles.parameterInput}
              value={makerFee}
              onChange={(e) => setMakerFee(parseFloat(e.target.value))}
              min={0}
              max={5}
              step={0.01}
              disabled={isRunning}
              title="Fee para órdenes limit (Stop Loss, Take Profit)"
            />
          </div>
          <div className={styles.parameterGroup}>
            <label className={styles.parameterLabel}>Taker Fee (%)</label>
            <input
              type="number"
              className={styles.parameterInput}
              value={takerFee}
              onChange={(e) => setTakerFee(parseFloat(e.target.value))}
              min={0}
              max={5}
              step={0.01}
              disabled={isRunning}
              title="Fee para órdenes market (entradas, salidas por señal)"
            />
          </div>
        </div>
      </div>

      {/* Boton de ejecucion */}
      <div className={styles.section}>
        {!isRunning ? (
          <button
            className={styles.button}
            onClick={handleRunBacktest}
            disabled={!canRun || isLoading}
          >
            {isLoading ? 'Iniciando...' : 'Ejecutar Backtest'}
          </button>
        ) : (
          <button className={`${styles.button} ${styles.buttonDanger}`} onClick={handleCancel}>
            Cancelar
          </button>
        )}
      </div>

      {/* Progreso */}
      {isRunning && currentJob && (
        <div className={styles.progressContainer}>
          <div className={styles.progressBar}>
            <div
              className={styles.progressFill}
              style={{ width: `${currentJob.progress.percentage}%` }}
            />
          </div>
          <div className={styles.progressText}>
            <span>{currentJob.progress.message || 'Ejecutando...'}</span>
            <span>{currentJob.progress.percentage.toFixed(0)}%</span>
          </div>
        </div>
      )}

      {/* Error */}
      {error && (
        <div className={styles.error}>
          <strong>Error:</strong> {error}
        </div>
      )}

      {/* Resultados */}
      {result && (
        <div className={styles.results}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h3 className={styles.resultsTitle}>Resultados</h3>
            <button
              className={`${styles.button} ${styles.buttonSecondary}`}
              style={{ width: 'auto', padding: '6px 12px', fontSize: 11 }}
              onClick={clearResult}
            >
              Limpiar
            </button>
          </div>

          <div className={styles.metricsGrid}>
            <div className={styles.metric}>
              <div className={styles.metricLabel}>Retorno Total</div>
              <div
                className={`${styles.metricValue} ${
                  result.metrics.total_return_pct >= 0 ? styles.metricPositive : styles.metricNegative
                }`}
              >
                {formatPercent(result.metrics.total_return_pct / 100)}
              </div>
            </div>

            <div className={styles.metric}>
              <div className={styles.metricLabel}>Sharpe Ratio</div>
              <div className={styles.metricValue}>{formatNumber(result.metrics.sharpe_ratio)}</div>
            </div>

            <div className={styles.metric}>
              <div className={styles.metricLabel}>Max Drawdown</div>
              <div className={`${styles.metricValue} ${styles.metricNegative}`}>
                {formatPercent(result.metrics.max_drawdown_pct / 100)}
              </div>
            </div>

            <div className={styles.metric}>
              <div className={styles.metricLabel}>Win Rate</div>
              <div className={styles.metricValue}>
                {formatPercent(result.metrics.win_rate_pct / 100)}
              </div>
            </div>

            <div className={styles.metric}>
              <div className={styles.metricLabel}>Profit Factor</div>
              <div className={styles.metricValue}>
                {formatNumber(result.metrics.profit_factor)}
              </div>
            </div>

            <div className={styles.metric}>
              <div className={styles.metricLabel}>Total Trades</div>
              <div className={styles.metricValue}>
                {result.metrics.total_trades}
              </div>
            </div>
          </div>

          {/* Comparación vs Buy & Hold */}
          <div className={styles.benchmarkComparison} style={{
            marginTop: 16,
            padding: 12,
            background: 'var(--bg-tertiary, #1e1e2e)',
            borderRadius: 8,
            border: '1px solid var(--border-color, #313244)'
          }}>
            <div style={{ fontSize: 11, color: 'var(--text-secondary, #a6adc8)', marginBottom: 8 }}>
              VS BUY & HOLD
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div>
                <div style={{ fontSize: 10, color: 'var(--text-secondary, #a6adc8)' }}>Buy & Hold</div>
                <div style={{
                  fontSize: 14,
                  fontWeight: 600,
                  color: (result.metrics.buy_hold_return_pct ?? 0) >= 0
                    ? 'var(--color-success, #a6e3a1)'
                    : 'var(--color-error, #f38ba8)'
                }}>
                  {((result.metrics.buy_hold_return_pct ?? 0) >= 0 ? '+' : '')}{(result.metrics.buy_hold_return_pct ?? 0).toFixed(2)}%
                </div>
              </div>
              <div style={{ fontSize: 20, color: 'var(--text-secondary, #a6adc8)' }}>→</div>
              <div>
                <div style={{ fontSize: 10, color: 'var(--text-secondary, #a6adc8)' }}>Estrategia</div>
                <div style={{
                  fontSize: 14,
                  fontWeight: 600,
                  color: result.metrics.total_return_pct >= 0
                    ? 'var(--color-success, #a6e3a1)'
                    : 'var(--color-error, #f38ba8)'
                }}>
                  {(result.metrics.total_return_pct >= 0 ? '+' : '')}{result.metrics.total_return_pct.toFixed(2)}%
                </div>
              </div>
              <div style={{ fontSize: 20, color: 'var(--text-secondary, #a6adc8)' }}>=</div>
              <div>
                <div style={{ fontSize: 10, color: 'var(--text-secondary, #a6adc8)' }}>Alpha</div>
                <div style={{
                  fontSize: 14,
                  fontWeight: 700,
                  color: (result.metrics.strategy_vs_hold_pct ?? 0) >= 0
                    ? 'var(--color-success, #a6e3a1)'
                    : 'var(--color-error, #f38ba8)'
                }}>
                  {((result.metrics.strategy_vs_hold_pct ?? 0) >= 0 ? '+' : '')}{(result.metrics.strategy_vs_hold_pct ?? 0).toFixed(2)}%
                </div>
              </div>
            </div>
          </div>

          {/* Botón Restablecer */}
          {totalTrades > 0 && (
            <div style={{ marginTop: 12 }}>
              <button
                className={`${styles.button} ${styles.buttonDanger}`}
                style={{ width: '100%' }}
                onClick={() => {
                  clearResult();
                  onResetBacktest?.();
                }}
              >
                Restablecer
              </button>
            </div>
          )}
        </div>
      )}

      {/* Estado vacio */}
      {!selectedStrategy && strategies.length === 0 && !isLoading && (
        <div className={styles.emptyState}>
          <svg
            className={styles.emptyStateIcon}
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
          >
            <path d="M3 3v18h18" />
            <path d="M7 14l4-4 4 4 5-5" />
          </svg>
          <div className={styles.emptyStateTitle}>Sin estrategias</div>
          <div className={styles.emptyStateText}>
            No hay estrategias disponibles. Verifica que el backend este corriendo.
          </div>
        </div>
      )}
    </div>
  );
}

export default BacktestPanel;
