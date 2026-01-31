/**
 * Panel de Paper Trading
 *
 * Permite iniciar, monitorear y controlar sesiones de paper trading en tiempo real.
 */

import { useState, useCallback, useEffect, useMemo } from 'react';
import {
  usePaperTrading,
  useBacktest,
  type PaperTradingTrade,
} from '../../integrations/tradloop';
import styles from './StrategyControl.module.css';

export interface PaperTradingPanelProps {
  exchange: string;
  symbol: string;
  timeframe: string;
  onTradesUpdate?: (trades: PaperTradingTrade[]) => void;
}

export function PaperTradingPanel({
  exchange,
  symbol,
  timeframe,
  onTradesUpdate,
}: PaperTradingPanelProps) {
  const { strategies: backtestStrategies } = useBacktest({ autoLoadStrategies: true });

  const {
    strategies,
    sessions,
    activeSession,
    activeSessionId,
    wsStatus,
    isLoading,
    error,
    loadStrategies,
    refreshSessions,
    start,
    stop,
    pause,
    resume,
    connectToSession,
    disconnect,
    deleteSession,
  } = usePaperTrading();

  const [selectedStrategy, setSelectedStrategy] = useState<string>('');
  const [initialBalance, setInitialBalance] = useState(10000);
  const [riskPerTrade, setRiskPerTrade] = useState(2);
  const [parameters, setParameters] = useState<Record<string, number>>({});

  // Cargar sesiones al montar
  useEffect(() => {
    loadStrategies();
    refreshSessions();
  }, [loadStrategies, refreshSessions]);

  // Combinar estrategias de backtest y paper trading
  const allStrategies = useMemo(() => {
    const combined = [...strategies];
    // Agregar estrategias de backtest si no estan ya
    for (const bs of backtestStrategies) {
      if (!combined.find((s) => s.id === bs.id)) {
        combined.push({
          id: bs.id,
          name: bs.name,
          description: bs.description,
          parameters: bs.parameters,
        });
      }
    }
    return combined;
  }, [strategies, backtestStrategies]);

  // Obtener estrategia seleccionada
  const strategy = useMemo(
    () => allStrategies.find((s) => s.id === selectedStrategy),
    [allStrategies, selectedStrategy]
  );

  // Inicializar parametros cuando cambia la estrategia
  useEffect(() => {
    if (strategy) {
      const defaultParams: Record<string, number> = {};
      for (const param of strategy.parameters) {
        if (typeof param.default === 'number') {
          defaultParams[param.name] = param.default;
        }
      }
      setParameters(defaultParams);
    }
  }, [strategy]);

  // Notificar trades al componente padre
  useEffect(() => {
    if (activeSession?.recent_trades && onTradesUpdate) {
      onTradesUpdate(activeSession.recent_trades);
    }
  }, [activeSession?.recent_trades, onTradesUpdate]);

  const handleParameterChange = useCallback((name: string, value: string) => {
    setParameters((prev) => ({
      ...prev,
      [name]: parseFloat(value) || 0,
    }));
  }, []);

  const handleStart = useCallback(async () => {
    if (!selectedStrategy || !exchange || !symbol) return;

    try {
      await start({
        strategy_id: selectedStrategy,
        exchange,
        symbol,
        timeframe,
        initial_balance: initialBalance,
        risk_per_trade: riskPerTrade / 100,
        parameters,
      });
    } catch (err) {
      console.error('Error starting paper trading:', err);
    }
  }, [selectedStrategy, exchange, symbol, timeframe, initialBalance, riskPerTrade, parameters, start]);

  const handleStop = useCallback(async () => {
    await stop();
  }, [stop]);

  const handlePause = useCallback(async () => {
    await pause();
  }, [pause]);

  const handleResume = useCallback(async () => {
    await resume();
  }, [resume]);

  const handleConnectToSession = useCallback(
    async (sessionId: string) => {
      await connectToSession(sessionId);
    },
    [connectToSession]
  );

  const handleDeleteSession = useCallback(
    async (sessionId: string) => {
      if (confirm('Eliminar esta sesion?')) {
        await deleteSession(sessionId);
      }
    },
    [deleteSession]
  );

  // Verificar si se puede iniciar
  const canStart = selectedStrategy && exchange && symbol && !activeSessionId;
  const isRunning = activeSession?.state?.is_running;
  const isPaused = activeSession?.state?.is_paused;

  // Formatear numeros
  const formatMoney = (value: number) => `$${value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  const formatPercent = (value: number) => `${value.toFixed(2)}%`;

  // Estado de conexion WebSocket
  const wsStatusColors: Record<string, string> = {
    connected: styles.statusCompleted,
    connecting: styles.statusQueued,
    disconnected: styles.statusCancelled,
    error: styles.statusFailed,
  };

  return (
    <div>
      {/* Si hay sesion activa, mostrar estado */}
      {activeSession ? (
        <div>
          {/* Estado de conexion */}
          <div className={styles.section}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span className={`${styles.statusBadge} ${wsStatusColors[wsStatus]}`}>
                {wsStatus === 'connected' ? 'Conectado' :
                 wsStatus === 'connecting' ? 'Conectando...' :
                 wsStatus === 'error' ? 'Error WS' : 'Desconectado'}
              </span>
              <button
                className={`${styles.button} ${styles.buttonSecondary}`}
                style={{ width: 'auto', padding: '4px 12px', fontSize: 11 }}
                onClick={disconnect}
              >
                Desconectar
              </button>
            </div>
          </div>

          {/* Info de la sesion */}
          <div className={styles.section}>
            <div className={styles.sectionTitle}>Sesion Activa</div>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
              <div><strong>ID:</strong> {activeSessionId}</div>
              <div><strong>Simbolo:</strong> {activeSession.state?.symbol}</div>
              <div><strong>Estrategia:</strong> {activeSession.state?.strategy_name}</div>
            </div>
          </div>

          {/* Metricas en vivo */}
          {activeSession.state && (
            <div className={styles.section}>
              <div className={styles.sectionTitle}>Estado en Vivo</div>
              <div className={styles.metricsGrid}>
                <div className={styles.metric}>
                  <div className={styles.metricLabel}>Balance</div>
                  <div className={styles.metricValue}>
                    {formatMoney(activeSession.state.balance)}
                  </div>
                </div>
                <div className={styles.metric}>
                  <div className={styles.metricLabel}>Equity</div>
                  <div className={styles.metricValue}>
                    {formatMoney(activeSession.state.equity)}
                  </div>
                </div>
                <div className={styles.metric}>
                  <div className={styles.metricLabel}>PnL Realizado</div>
                  <div className={`${styles.metricValue} ${activeSession.state.realized_pnl >= 0 ? styles.metricPositive : styles.metricNegative}`}>
                    {formatMoney(activeSession.state.realized_pnl)}
                  </div>
                </div>
                <div className={styles.metric}>
                  <div className={styles.metricLabel}>PnL No Realizado</div>
                  <div className={`${styles.metricValue} ${activeSession.state.unrealized_pnl >= 0 ? styles.metricPositive : styles.metricNegative}`}>
                    {formatMoney(activeSession.state.unrealized_pnl)}
                  </div>
                </div>
                <div className={styles.metric}>
                  <div className={styles.metricLabel}>Win Rate</div>
                  <div className={styles.metricValue}>
                    {formatPercent(activeSession.state.win_rate)}
                  </div>
                </div>
                <div className={styles.metric}>
                  <div className={styles.metricLabel}>Trades</div>
                  <div className={styles.metricValue}>
                    {activeSession.state.winning_trades}/{activeSession.state.total_trades}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Posiciones abiertas */}
          {activeSession.positions && activeSession.positions.length > 0 && (
            <div className={styles.section}>
              <div className={styles.sectionTitle}>Posiciones Abiertas ({activeSession.positions.length})</div>
              {activeSession.positions.map((pos) => (
                <div
                  key={pos.id}
                  style={{
                    padding: 8,
                    background: 'var(--bg-primary)',
                    borderRadius: 4,
                    marginBottom: 8,
                    fontSize: 11,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: pos.side === 'long' ? '#a6e3a1' : '#f38ba8', fontWeight: 600 }}>
                      {pos.side.toUpperCase()}
                    </span>
                    <span>{pos.quantity.toFixed(6)} @ {pos.entry_price.toFixed(2)}</span>
                  </div>
                  <div style={{ color: pos.unrealized_pnl >= 0 ? '#a6e3a1' : '#f38ba8' }}>
                    PnL: {formatMoney(pos.unrealized_pnl)}
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Trades recientes */}
          {activeSession.recent_trades && activeSession.recent_trades.length > 0 && (
            <div className={styles.section}>
              <div className={styles.sectionTitle}>Trades Recientes</div>
              <div style={{ maxHeight: 200, overflowY: 'auto' }}>
                {activeSession.recent_trades.slice(0, 10).map((trade) => (
                  <div
                    key={trade.id}
                    style={{
                      padding: 6,
                      borderBottom: '1px solid var(--border-color)',
                      fontSize: 10,
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span style={{ color: trade.side === 'long' ? '#a6e3a1' : '#f38ba8' }}>
                        {trade.side.toUpperCase()}
                      </span>
                      <span className={trade.pnl >= 0 ? styles.metricPositive : styles.metricNegative}>
                        {formatMoney(trade.pnl)} ({formatPercent(trade.return_pct)})
                      </span>
                    </div>
                    <div style={{ color: 'var(--text-muted)' }}>
                      {trade.entry_price.toFixed(2)} → {trade.exit_price.toFixed(2)} | {trade.exit_reason}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Controles */}
          <div className={styles.section}>
            <div style={{ display: 'flex', gap: 8 }}>
              {isRunning && !isPaused && (
                <button className={`${styles.button} ${styles.buttonSecondary}`} onClick={handlePause}>
                  Pausar
                </button>
              )}
              {isPaused && (
                <button className={styles.button} onClick={handleResume}>
                  Reanudar
                </button>
              )}
              <button className={`${styles.button} ${styles.buttonDanger}`} onClick={handleStop}>
                Detener
              </button>
            </div>
          </div>
        </div>
      ) : (
        /* Formulario para iniciar nueva sesion */
        <div>
          {/* Seleccion de estrategia */}
          <div className={styles.section}>
            <div className={styles.sectionTitle}>Estrategia</div>
            <select
              className={styles.select}
              value={selectedStrategy}
              onChange={(e) => setSelectedStrategy(e.target.value)}
              disabled={isLoading}
            >
              <option value="">Seleccionar estrategia...</option>
              {allStrategies.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
            {strategy && (
              <p style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 4 }}>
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
                      value={parameters[param.name] ?? param.default}
                      onChange={(e) => handleParameterChange(param.name, e.target.value)}
                      min={param.min_value}
                      max={param.max_value}
                      step={param.step || 1}
                      disabled={isLoading}
                    />
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Configuracion */}
          <div className={styles.section}>
            <div className={styles.sectionTitle}>Configuracion</div>
            <div className={styles.parameterGrid}>
              <div className={styles.parameterGroup}>
                <label className={styles.parameterLabel}>Capital Inicial</label>
                <input
                  type="number"
                  className={styles.parameterInput}
                  value={initialBalance}
                  onChange={(e) => setInitialBalance(parseFloat(e.target.value))}
                  min={100}
                  step={100}
                  disabled={isLoading}
                />
              </div>
              <div className={styles.parameterGroup}>
                <label className={styles.parameterLabel}>Riesgo por Trade (%)</label>
                <input
                  type="number"
                  className={styles.parameterInput}
                  value={riskPerTrade}
                  onChange={(e) => setRiskPerTrade(parseFloat(e.target.value))}
                  min={0.1}
                  max={10}
                  step={0.1}
                  disabled={isLoading}
                />
              </div>
            </div>
          </div>

          {/* Boton iniciar */}
          <div className={styles.section}>
            <button
              className={styles.button}
              onClick={handleStart}
              disabled={!canStart || isLoading}
            >
              {isLoading ? 'Iniciando...' : 'Iniciar Paper Trading'}
            </button>
          </div>

          {/* Sesiones existentes */}
          {sessions.length > 0 && (
            <div className={styles.section}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                <div className={styles.sectionTitle} style={{ marginBottom: 0 }}>Sesiones Existentes</div>
                {sessions.some(s => !s.is_running) && (
                  <button
                    style={{
                      padding: '4px 8px',
                      fontSize: 10,
                      background: '#f38ba8',
                      border: 'none',
                      borderRadius: 4,
                      color: 'var(--bg-primary)',
                      cursor: 'pointer',
                    }}
                    onClick={async () => {
                      if (confirm('¿Eliminar todas las sesiones detenidas?')) {
                        const stoppedSessions = sessions.filter(s => !s.is_running);
                        for (const session of stoppedSessions) {
                          await deleteSession(session.id);
                        }
                      }
                    }}
                  >
                    Eliminar Detenidas
                  </button>
                )}
              </div>
              {sessions.map((session) => (
                <div
                  key={session.id}
                  style={{
                    padding: 8,
                    background: 'var(--bg-primary)',
                    borderRadius: 4,
                    marginBottom: 8,
                    fontSize: 11,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <div>
                      <strong>{session.symbol}</strong>
                      <span style={{ marginLeft: 8, color: 'var(--text-muted)' }}>
                        {session.strategy_id}
                      </span>
                    </div>
                    <span className={`${styles.statusBadge} ${session.is_running ? styles.statusRunning : styles.statusCancelled}`}>
                      {session.is_running ? 'Activa' : 'Detenida'}
                    </span>
                  </div>
                  <div style={{ marginTop: 6, display: 'flex', gap: 8 }}>
                    <button
                      style={{
                        padding: '2px 8px',
                        fontSize: 10,
                        background: 'var(--accent-color)',
                        border: 'none',
                        borderRadius: 4,
                        color: 'var(--bg-primary)',
                        cursor: 'pointer',
                      }}
                      onClick={() => handleConnectToSession(session.id)}
                    >
                      Conectar
                    </button>
                    <button
                      style={{
                        padding: '2px 8px',
                        fontSize: 10,
                        background: '#f38ba8',
                        border: 'none',
                        borderRadius: 4,
                        color: 'var(--bg-primary)',
                        cursor: 'pointer',
                      }}
                      onClick={() => handleDeleteSession(session.id)}
                    >
                      Eliminar
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Error */}
      {error && (
        <div className={styles.error}>
          <strong>Error:</strong> {error}
        </div>
      )}
    </div>
  );
}

export default PaperTradingPanel;
