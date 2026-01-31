import { useState, useCallback, useEffect } from 'react';
import type {
  Trade,
  TradeDisplayOptions,
  PerformanceMetrics,
  StrategyInfo,
  TradeStats,
} from './types';
import styles from './TradeOverlay.module.css';

interface TradeOverlayProps {
  isVisible: boolean;
  trades: Trade[];
  stats: TradeStats;
  performance: PerformanceMetrics | null;
  displayOptions: TradeDisplayOptions;
  isLoading: boolean;
  error: string | null;
  strategies: StrategyInfo[];
  selectedStrategy: string | null;
  apiBaseUrl: string;
  onDisplayOptionsChange: (options: Partial<TradeDisplayOptions>) => void;
  onClose: () => void;
  onFetchTrades: (strategyId: string) => void;
  onFetchStrategies: () => void;
  onClearTrades: () => void;
}

export function TradeOverlay({
  isVisible,
  trades,
  stats,
  performance,
  displayOptions,
  isLoading,
  error,
  strategies,
  selectedStrategy,
  apiBaseUrl,
  onDisplayOptionsChange,
  onClose,
  onFetchTrades,
  onFetchStrategies,
  onClearTrades,
}: TradeOverlayProps) {
  const [manualStrategyId, setManualStrategyId] = useState('');
  const [showPerformance, setShowPerformance] = useState(false);

  // Cargar estrategias cuando se abre el overlay
  useEffect(() => {
    if (isVisible && strategies.length === 0) {
      onFetchStrategies();
    }
  }, [isVisible, strategies.length, onFetchStrategies]);

  const handleLoadTrades = useCallback(() => {
    const strategyId = manualStrategyId.trim();
    if (strategyId) {
      onFetchTrades(strategyId);
    }
  }, [manualStrategyId, onFetchTrades]);

  const handleSelectStrategy = useCallback(
    (e: React.ChangeEvent<HTMLSelectElement>) => {
      const strategyId = e.target.value;
      if (strategyId) {
        setManualStrategyId(strategyId);
        onFetchTrades(strategyId);
      }
    },
    [onFetchTrades]
  );

  const handleToggleOption = useCallback(
    (key: keyof TradeDisplayOptions) => {
      onDisplayOptionsChange({ [key]: !displayOptions[key] });
    },
    [displayOptions, onDisplayOptionsChange]
  );

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent) => {
      if (e.key === 'Enter') {
        handleLoadTrades();
      }
    },
    [handleLoadTrades]
  );

  if (!isVisible) return null;

  return (
    <div className={styles.overlay}>
      {/* Header */}
      <div className={styles.header}>
        <h3 className={styles.title}>Trade Viewer</h3>
        <button
          className={styles.closeButton}
          onClick={onClose}
          title="Cerrar"
        >
          &times;
        </button>
      </div>

      {/* Selector de estrategia */}
      <div className={styles.section}>
        <label className={styles.label}>Strategy</label>
        <div className={styles.inputGroup}>
          {strategies.length > 0 ? (
            <select
              className={styles.select}
              value={selectedStrategy || ''}
              onChange={handleSelectStrategy}
            >
              <option value="">Select strategy...</option>
              {strategies.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}{s.totalTrades > 0 ? ` (${s.symbol}) - ${s.totalTrades} trades` : ''}
                </option>
              ))}
            </select>
          ) : (
            <input
              type="text"
              className={styles.input}
              placeholder="Strategy ID..."
              value={manualStrategyId}
              onChange={(e) => setManualStrategyId(e.target.value)}
              onKeyDown={handleKeyDown}
            />
          )}
        </div>
        <div className={styles.buttonRow}>
          <button
            className={styles.button}
            onClick={handleLoadTrades}
            disabled={!manualStrategyId.trim() || isLoading}
          >
            {isLoading ? 'Loading...' : 'Load Trades'}
          </button>
          <button
            className={styles.buttonSecondary}
            onClick={onFetchStrategies}
            title="Refresh strategies list"
          >
            Refresh
          </button>
          {trades.length > 0 && (
            <button
              className={styles.buttonSecondary}
              onClick={onClearTrades}
              title="Clear trades"
            >
              Clear
            </button>
          )}
        </div>
      </div>

      {/* Error */}
      {error && <div className={styles.error}>{error}</div>}

      {/* Estadísticas */}
      {trades.length > 0 && (
        <div className={styles.section}>
          <label className={styles.label}>Statistics</label>
          <div className={styles.statsGrid}>
            <div className={styles.stat}>
              <span className={styles.statLabel}>Total</span>
              <span className={styles.statValue}>{stats.totalTrades}</span>
            </div>
            <div className={styles.stat}>
              <span className={styles.statLabel}>Win Rate</span>
              <span className={styles.statValue}>
                {stats.winRate.toFixed(1)}%
              </span>
            </div>
            <div className={styles.stat}>
              <span className={styles.statLabel}>Long</span>
              <span className={styles.statValue}>{stats.longTrades}</span>
            </div>
            <div className={styles.stat}>
              <span className={styles.statLabel}>Short</span>
              <span className={styles.statValue}>{stats.shortTrades}</span>
            </div>
            <div className={styles.stat}>
              <span className={styles.statLabel}>Total P&L</span>
              <span
                className={styles.statValue}
                data-positive={stats.totalPnl > 0 ? 'true' : undefined}
                data-negative={stats.totalPnl < 0 ? 'true' : undefined}
              >
                {stats.totalPnl >= 0 ? '+' : ''}
                {stats.totalPnl.toFixed(2)}
              </span>
            </div>
            <div className={styles.stat}>
              <span className={styles.statLabel}>Avg Return</span>
              <span
                className={styles.statValue}
                data-positive={stats.avgReturnPct > 0 ? 'true' : undefined}
                data-negative={stats.avgReturnPct < 0 ? 'true' : undefined}
              >
                {stats.avgReturnPct >= 0 ? '+' : ''}
                {stats.avgReturnPct.toFixed(2)}%
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Opciones de visualización */}
      <div className={styles.section}>
        <label className={styles.label}>Display Options</label>
        <div className={styles.optionsGrid}>
          <label className={styles.checkbox}>
            <input
              type="checkbox"
              checked={displayOptions.showEntryMarkers}
              onChange={() => handleToggleOption('showEntryMarkers')}
            />
            <span>Entry markers</span>
          </label>
          <label className={styles.checkbox}>
            <input
              type="checkbox"
              checked={displayOptions.showExitMarkers}
              onChange={() => handleToggleOption('showExitMarkers')}
            />
            <span>Exit markers</span>
          </label>
          <label className={styles.checkbox}>
            <input
              type="checkbox"
              checked={displayOptions.showConnectingLines}
              onChange={() => handleToggleOption('showConnectingLines')}
            />
            <span>Connecting lines</span>
          </label>
          <label className={styles.checkbox}>
            <input
              type="checkbox"
              checked={displayOptions.showLabels}
              onChange={() => handleToggleOption('showLabels')}
            />
            <span>Labels</span>
          </label>
          <label className={styles.checkbox}>
            <input
              type="checkbox"
              checked={displayOptions.highlightProfitable}
              onChange={() => handleToggleOption('highlightProfitable')}
            />
            <span>Highlight zones</span>
          </label>
        </div>
      </div>

      {/* Métricas de performance avanzadas */}
      {performance && (
        <div className={styles.section}>
          <button
            className={styles.expandButton}
            onClick={() => setShowPerformance(!showPerformance)}
          >
            {showPerformance ? 'Hide' : 'Show'} Performance Metrics
          </button>

          {showPerformance && (
            <div className={styles.performanceGrid}>
              <div className={styles.metric}>
                <span>Profit Factor</span>
                <span>
                  {performance.profitFactor === Infinity
                    ? '∞'
                    : performance.profitFactor.toFixed(2)}
                </span>
              </div>
              <div className={styles.metric}>
                <span>Sharpe Ratio</span>
                <span>{performance.sharpeRatio.toFixed(2)}</span>
              </div>
              <div className={styles.metric}>
                <span>Max Drawdown</span>
                <span data-negative="true">
                  {performance.maxDrawdownPct.toFixed(2)}%
                </span>
              </div>
              <div className={styles.metric}>
                <span>Total Return</span>
                <span
                  data-positive={
                    performance.totalReturnPct > 0 ? 'true' : undefined
                  }
                  data-negative={
                    performance.totalReturnPct < 0 ? 'true' : undefined
                  }
                >
                  {performance.totalReturnPct >= 0 ? '+' : ''}
                  {performance.totalReturnPct.toFixed(2)}%
                </span>
              </div>
              <div className={styles.metric}>
                <span>Final Capital</span>
                <span>${performance.finalCapital.toLocaleString()}</span>
              </div>
              <div className={styles.metric}>
                <span>Avg Win</span>
                <span data-positive="true">
                  +${performance.avgWin.toFixed(2)}
                </span>
              </div>
              <div className={styles.metric}>
                <span>Avg Loss</span>
                <span data-negative="true">
                  ${performance.avgLoss.toFixed(2)}
                </span>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Info de conexión */}
      <div className={styles.footer}>
        <span className={styles.footerText}>
          API: {apiBaseUrl}
        </span>
      </div>
    </div>
  );
}
