/**
 * Panel de navegacion de trades
 *
 * Se muestra debajo del grafico de velas cuando hay un backtest activo.
 * Permite navegar entre trades, filtrarlos y exportar a CSV.
 */

import { useCallback, useEffect, useMemo, useState } from 'react';
import type { BacktestTrade } from '../../integrations/tradloop';
import { useTimezoneStore } from '../../stores/timezoneStore';
import { formatTimestamp } from '../../utils/timezone';
import styles from './TradeNavigatorPanel.module.css';

// Interfaz para estadísticas de grupo
interface GroupStats {
  totalPnl: number;
  totalReturnPct: number;
  totalQuantity: number;
  totalParts: number;
  trades: BacktestTrade[];
}

export interface TradeNavigatorPanelProps {
  trades: BacktestTrade[];
  selectedIndex: number;
  onSelectIndex: (index: number) => void;
  onReset: () => void;
}

type ResultFilter = 'all' | 'winner' | 'loser';
type PositionTypeFilter = 'all' | 'LONG' | 'SHORT';

export function TradeNavigatorPanel({
  trades,
  selectedIndex,
  onSelectIndex,
  onReset,
}: TradeNavigatorPanelProps) {
  const timezone = useTimezoneStore((state) => state.timezone);
  // Estados de filtros
  const [reasonFilter, setReasonFilter] = useState<string>('all');
  const [resultFilter, setResultFilter] = useState<ResultFilter>('all');
  const [positionTypeFilter, setPositionTypeFilter] = useState<PositionTypeFilter>('all');

  // Obtener razones únicas de los trades
  const uniqueReasons = useMemo(() => {
    const reasons = new Set<string>();
    trades.forEach(t => {
      if (t.reason) reasons.add(t.reason);
    });
    return Array.from(reasons).sort();
  }, [trades]);

  // Agrupar trades por group_id
  const tradeGroups = useMemo(() => {
    const groups = new Map<string, GroupStats>();

    for (const trade of trades) {
      if (trade.group_id) {
        const existing = groups.get(trade.group_id);
        if (existing) {
          existing.trades.push(trade);
          existing.totalPnl += trade.pnl;
          existing.totalQuantity += trade.quantity;
          existing.totalParts += 1;
        } else {
          groups.set(trade.group_id, {
            totalPnl: trade.pnl,
            totalReturnPct: 0, // Calculamos después
            totalQuantity: trade.quantity,
            totalParts: 1,
            trades: [trade],
          });
        }
      }
    }

    // Ordenar trades dentro de cada grupo y calcular return %
    for (const [groupId, stats] of groups) {
      stats.trades.sort((a, b) => (a.partial_sequence ?? 1) - (b.partial_sequence ?? 1));
      // Calcular return % total basado en entry price del primer trade
      if (stats.trades.length > 0) {
        const entryPrice = stats.trades[0].entry_price;
        const totalPositionValue = entryPrice * stats.totalQuantity;
        stats.totalReturnPct = totalPositionValue > 0 ? (stats.totalPnl / totalPositionValue) * 100 : 0;
      }
      groups.set(groupId, stats);
    }

    return groups;
  }, [trades]);

  // Filtrar trades
  const filteredTrades = useMemo(() => {
    return trades.filter(trade => {
      // Filtro por razón
      if (reasonFilter !== 'all' && trade.reason !== reasonFilter) return false;
      // Filtro por resultado
      if (resultFilter === 'winner' && trade.pnl <= 0) return false;
      if (resultFilter === 'loser' && trade.pnl >= 0) return false;
      // Filtro por tipo de posición
      if (positionTypeFilter !== 'all' && trade.position_type !== positionTypeFilter) return false;
      return true;
    });
  }, [trades, reasonFilter, resultFilter, positionTypeFilter]);

  // Estadísticas del subset filtrado (agrupando por posición)
  const filteredStats = useMemo(() => {
    // Agrupar trades por group_id para calcular win rate por posición
    const groupPnl = new Map<string, number>();
    const individualTrades: number[] = [];

    for (const trade of filteredTrades) {
      if (trade.group_id) {
        // Trade pertenece a un grupo - acumular P&L
        const currentPnl = groupPnl.get(trade.group_id) ?? 0;
        groupPnl.set(trade.group_id, currentPnl + trade.pnl);
      } else {
        // Trade individual
        individualTrades.push(trade.pnl);
      }
    }

    // Calcular winners/losers por posición (grupos + individuales)
    let winners = 0;
    let losers = 0;
    const positionPnls: number[] = [];

    // Contar grupos
    for (const pnl of groupPnl.values()) {
      positionPnls.push(pnl);
      if (pnl > 0) winners++;
      else if (pnl < 0) losers++;
    }

    // Contar individuales
    for (const pnl of individualTrades) {
      positionPnls.push(pnl);
      if (pnl > 0) winners++;
      else if (pnl < 0) losers++;
    }

    const totalPositions = positionPnls.length;
    const winRate = totalPositions > 0 ? (winners / totalPositions) * 100 : 0;
    const lossRate = totalPositions > 0 ? (losers / totalPositions) * 100 : 0;
    const totalPnl = filteredTrades.reduce((sum, t) => sum + t.pnl, 0);

    // Calcular avg win/loss por posición
    const winningPnls = positionPnls.filter(p => p > 0);
    const losingPnls = positionPnls.filter(p => p < 0);
    const avgWin = winningPnls.length > 0
      ? winningPnls.reduce((sum, p) => sum + p, 0) / winningPnls.length
      : 0;
    const avgLoss = losingPnls.length > 0
      ? losingPnls.reduce((sum, p) => sum + p, 0) / losingPnls.length
      : 0;
    const profitFactor = avgLoss !== 0
      ? Math.abs((avgWin * winners) / (avgLoss * losers))
      : winners > 0 ? Infinity : 0;

    return {
      winners,
      losers,
      total: filteredTrades.length,  // Total de registros (para navegación)
      totalPositions,                 // Total de posiciones (para win rate)
      winRate,
      lossRate,
      totalPnl,
      avgWin,
      avgLoss,
      profitFactor
    };
  }, [filteredTrades]);

  // Índice del trade seleccionado en el array filtrado
  const selectedFilteredIndex = useMemo(() => {
    if (selectedIndex < 0) return -1;
    const selectedTrade = trades[selectedIndex];
    return filteredTrades.findIndex(t =>
      t.entry_time === selectedTrade?.entry_time &&
      t.exit_time === selectedTrade?.exit_time
    );
  }, [selectedIndex, trades, filteredTrades]);

  const totalTrades = filteredTrades.length;
  const currentTrade = selectedFilteredIndex >= 0 ? filteredTrades[selectedFilteredIndex] : null;

  // Obtener información de grupo del trade actual
  const currentGroupInfo = useMemo(() => {
    if (!currentTrade || !currentTrade.group_id) return null;
    const groupStats = tradeGroups.get(currentTrade.group_id);
    if (!groupStats || groupStats.totalParts <= 1) return null;

    const currentSequence = currentTrade.partial_sequence ?? 1;
    return {
      groupId: currentTrade.group_id,
      currentSequence,
      totalParts: groupStats.totalParts,
      totalPnl: groupStats.totalPnl,
      totalReturnPct: groupStats.totalReturnPct,
      totalQuantity: groupStats.totalQuantity,
      trades: groupStats.trades,
    };
  }, [currentTrade, tradeGroups]);

  const handlePrevTrade = useCallback(() => {
    if (totalTrades === 0) return;
    let newFilteredIndex: number;
    if (selectedFilteredIndex <= 0) {
      newFilteredIndex = totalTrades - 1;
    } else {
      newFilteredIndex = selectedFilteredIndex - 1;
    }
    // Encontrar el índice real en trades[]
    const selectedTrade = filteredTrades[newFilteredIndex];
    const realIndex = trades.findIndex(t =>
      t.entry_time === selectedTrade.entry_time &&
      t.exit_time === selectedTrade.exit_time
    );
    onSelectIndex(realIndex);
  }, [totalTrades, selectedFilteredIndex, filteredTrades, trades, onSelectIndex]);

  const handleNextTrade = useCallback(() => {
    if (totalTrades === 0) return;
    let newFilteredIndex: number;
    if (selectedFilteredIndex >= totalTrades - 1 || selectedFilteredIndex < 0) {
      newFilteredIndex = 0;
    } else {
      newFilteredIndex = selectedFilteredIndex + 1;
    }
    // Encontrar el índice real en trades[]
    const selectedTrade = filteredTrades[newFilteredIndex];
    const realIndex = trades.findIndex(t =>
      t.entry_time === selectedTrade.entry_time &&
      t.exit_time === selectedTrade.exit_time
    );
    onSelectIndex(realIndex);
  }, [totalTrades, selectedFilteredIndex, filteredTrades, trades, onSelectIndex]);

  // Resetear filtros
  const handleResetFilters = useCallback(() => {
    setReasonFilter('all');
    setResultFilter('all');
    setPositionTypeFilter('all');
  }, []);

  // Exportar CSV
  const handleExportCSV = useCallback(() => {
    if (filteredTrades.length === 0) return;

    const headers = [
      'trade_number',
      'position_type',
      'entry_time',
      'exit_time',
      'duration_hours',
      'entry_equity',
      'exit_equity',
      'entry_price',
      'exit_price',
      'stop_loss_price',
      'take_profit_price',
      'quantity',
      'bars_open',
      'reason',
      'pnl',
      'return_pct',
      'cumulative_pnl',
      'commission_total',
      'entry_fee_type',
      'commission_entry',
      'exit_fee_type',
      'commission_exit',
      'result',
      // Campos de grupo
      'is_partial',
      'group_id',
      'partial_sequence',
      'parent_trade_id',
    ];

    const rows = filteredTrades.map((t, idx) => [
      idx + 1,
      t.position_type,
      t.entry_time,
      t.exit_time,
      calculateDurationHours(t.entry_time, t.exit_time).toFixed(2),
      t.entry_equity ?? '',
      t.exit_equity ?? '',
      t.entry_price,
      t.exit_price,
      t.stop_loss_price ?? '',
      t.take_profit_price ?? '',
      t.quantity,
      t.bars_open ?? '',
      t.reason,
      t.pnl.toFixed(2),
      t.return_pct.toFixed(2),
      t.cumulative_pnl?.toFixed(2) ?? '',
      t.commission_total?.toFixed(2) ?? '',
      t.commission_entry_type ?? '',
      t.commission_entry?.toFixed(2) ?? '',
      t.commission_exit_type ?? '',
      t.commission_exit?.toFixed(2) ?? '',
      t.pnl > 0 ? 'Ganador' : 'Perdedor',
      // Campos de grupo
      t.is_partial ? 'Si' : 'No',
      t.group_id ?? '',
      t.partial_sequence ?? '',
      t.parent_trade_id ?? '',
    ]);

    // Agregar métricas resumidas al final
    const emptyRow = Array(headers.length).fill('');
    const summaryRows = [
      emptyRow,
      [...Array(13).fill(''), 'RESUMEN', ...Array(headers.length - 14).fill('')],
      [...Array(13).fill(''), 'Total Trades', filteredStats.total, ...Array(headers.length - 15).fill('')],
      [...Array(13).fill(''), 'Win Rate %', filteredStats.winRate.toFixed(2), ...Array(headers.length - 15).fill('')],
      [...Array(13).fill(''), 'Profit Factor', filteredStats.profitFactor === Infinity ? 'Inf' : filteredStats.profitFactor.toFixed(2), ...Array(headers.length - 15).fill('')],
      [...Array(13).fill(''), 'Total P&L', filteredStats.totalPnl.toFixed(2), ...Array(headers.length - 15).fill('')],
      [...Array(13).fill(''), 'Avg Win', filteredStats.avgWin.toFixed(2), ...Array(headers.length - 15).fill('')],
      [...Array(13).fill(''), 'Avg Loss', filteredStats.avgLoss.toFixed(2), ...Array(headers.length - 15).fill('')],
    ];

    const csvContent = [
      headers.join(','),
      ...rows.map(row => row.map(cell =>
        typeof cell === 'string' && cell.includes(',') ? `"${cell}"` : cell
      ).join(',')),
      ...summaryRows.map(row => row.join(',')),
    ].join('\n');

    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    const url = URL.createObjectURL(blob);
    link.setAttribute('href', url);
    link.setAttribute('download', `trades_report_${new Date().toISOString().slice(0, 10)}.csv`);
    link.style.visibility = 'hidden';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  }, [filteredTrades, filteredStats]);

  // Formatters
  const formatPercent = (value: number | null | undefined) => {
    if (value === null || value === undefined || isNaN(value)) return 'N/A';
    return `${(value * 100).toFixed(2)}%`;
  };

  const formatNumber = (value: number | null | undefined) => {
    if (value === null || value === undefined || isNaN(value)) return 'N/A';
    return value.toFixed(2);
  };

  const formatCurrency = (value: number | null | undefined) => {
    if (value === null || value === undefined || isNaN(value)) return 'N/A';
    return `$${value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  };

  const calculateDurationHours = (entryTime: string, exitTime: string): number => {
    const entry = new Date(entryTime).getTime();
    const exit = new Date(exitTime).getTime();
    return (exit - entry) / (1000 * 60 * 60); // miliseconds to hours
  };

  const formatDuration = (hours: number): string => {
    if (hours < 1) {
      const minutes = Math.round(hours * 60);
      return `${minutes}m`;
    } else if (hours < 24) {
      return `${hours.toFixed(1)}h`;
    } else {
      const days = Math.floor(hours / 24);
      const remainingHours = hours % 24;
      return `${days}d ${remainingHours.toFixed(0)}h`;
    }
  };

  const hasActiveFilters = reasonFilter !== 'all' || resultFilter !== 'all' || positionTypeFilter !== 'all';

  // Keyboard navigation with arrow keys
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      // Only handle if no input/select is focused
      const activeElement = document.activeElement;
      const isInputFocused = activeElement?.tagName === 'INPUT' ||
                             activeElement?.tagName === 'SELECT' ||
                             activeElement?.tagName === 'TEXTAREA';

      if (isInputFocused) return;

      if (event.key === 'ArrowLeft') {
        event.preventDefault();
        handlePrevTrade();
      } else if (event.key === 'ArrowRight') {
        event.preventDefault();
        handleNextTrade();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [handlePrevTrade, handleNextTrade]);

  return (
    <div className={styles.container}>
      <div className={styles.header}>
        <span className={styles.title}>NAVEGAR TRADES</span>
        <div className={styles.headerActions}>
          {hasActiveFilters && (
            <button className={styles.clearFiltersButton} onClick={handleResetFilters}>
              Limpiar filtros
            </button>
          )}
          <button className={styles.resetButton} onClick={onReset}>
            Restablecer
          </button>
        </div>
      </div>

      {/* Filtros */}
      <div className={styles.filtersRow}>
        <div className={styles.filterGroup}>
          <label className={styles.filterLabel}>Razón:</label>
          <select
            className={styles.filterSelect}
            value={reasonFilter}
            onChange={e => setReasonFilter(e.target.value)}
          >
            <option value="all">Todos</option>
            {uniqueReasons.map(reason => (
              <option key={reason} value={reason}>{reason}</option>
            ))}
          </select>
        </div>

        <div className={styles.filterGroup}>
          <label className={styles.filterLabel}>Resultado:</label>
          <div className={styles.filterToggleGroup}>
            <button
              className={`${styles.filterToggle} ${resultFilter === 'all' ? styles.active : ''}`}
              onClick={() => setResultFilter('all')}
            >
              Todos
            </button>
            <button
              className={`${styles.filterToggle} ${styles.winner} ${resultFilter === 'winner' ? styles.active : ''}`}
              onClick={() => setResultFilter('winner')}
            >
              Ganadores
            </button>
            <button
              className={`${styles.filterToggle} ${styles.loser} ${resultFilter === 'loser' ? styles.active : ''}`}
              onClick={() => setResultFilter('loser')}
            >
              Perdedores
            </button>
          </div>
        </div>

        <div className={styles.filterGroup}>
          <label className={styles.filterLabel}>Tipo:</label>
          <div className={styles.filterToggleGroup}>
            <button
              className={`${styles.filterToggle} ${positionTypeFilter === 'all' ? styles.active : ''}`}
              onClick={() => setPositionTypeFilter('all')}
            >
              Todos
            </button>
            <button
              className={`${styles.filterToggle} ${styles.long} ${positionTypeFilter === 'LONG' ? styles.active : ''}`}
              onClick={() => setPositionTypeFilter('LONG')}
            >
              LONG
            </button>
            <button
              className={`${styles.filterToggle} ${styles.short} ${positionTypeFilter === 'SHORT' ? styles.active : ''}`}
              onClick={() => setPositionTypeFilter('SHORT')}
            >
              SHORT
            </button>
          </div>
        </div>

        <button
          className={styles.exportButton}
          onClick={handleExportCSV}
          disabled={filteredTrades.length === 0}
          title="Exportar trades filtrados a CSV"
        >
          📥 Exportar CSV
        </button>
      </div>

      {/* Estadísticas filtradas */}
      <div className={styles.statsRow}>
        <span className={styles.statsItem}>
          Mostrando <strong>{filteredTrades.length}</strong> de <strong>{trades.length}</strong> trades
          {filteredStats.totalPositions !== filteredStats.total && (
            <> (<strong>{filteredStats.totalPositions}</strong> posiciones)</>
          )}
        </span>
        <span className={styles.statsDivider}>|</span>
        <span className={`${styles.statsItem} ${styles.winnersStats}`}>
          Ganadores: <strong>{filteredStats.winners}</strong> ({filteredStats.winRate.toFixed(1)}%)
        </span>
        <span className={styles.statsDivider}>|</span>
        <span className={`${styles.statsItem} ${styles.losersStats}`}>
          Perdedores: <strong>{filteredStats.losers}</strong> ({filteredStats.lossRate.toFixed(1)}%)
        </span>
      </div>

      <div className={styles.content}>
        {/* Navigation controls */}
        <div className={styles.navigation}>
          <button
            className={styles.navButton}
            onClick={handlePrevTrade}
            disabled={totalTrades === 0}
          >
            ←
          </button>
          <div className={styles.counter}>
            {selectedFilteredIndex >= 0 ? (
              <span>Trade {selectedFilteredIndex + 1} / {totalTrades}</span>
            ) : (
              <span className={styles.counterMuted}>-- / {totalTrades}</span>
            )}
          </div>
          <button
            className={styles.navButton}
            onClick={handleNextTrade}
            disabled={totalTrades === 0}
          >
            →
          </button>
        </div>

        {/* Trade details */}
        {currentTrade ? (
          <div className={styles.tradeDetails}>
            <div className={styles.tradeHeader}>
              <div className={styles.tradeHeaderTop}>
                <span
                  className={`${styles.positionType} ${
                    currentTrade.position_type === 'LONG' ? styles.long : styles.short
                  }`}
                >
                  {currentTrade.position_type}
                </span>
                {/* Badge de secuencia si es parte de un grupo */}
                {currentGroupInfo && (
                  <span className={styles.sequenceBadge}>
                    {currentGroupInfo.currentSequence}/{currentGroupInfo.totalParts}
                  </span>
                )}
                {/* Badge de parcial */}
                {currentTrade.is_partial && (
                  <span className={styles.partialBadge}>PARCIAL</span>
                )}
              </div>
              <span
                className={`${styles.pnl} ${
                  currentTrade.pnl >= 0 ? styles.positive : styles.negative
                }`}
              >
                {currentTrade.pnl >= 0 ? '+' : ''}
                {formatNumber(currentTrade.pnl)} ({currentTrade.pnl >= 0 ? '+' : ''}
                {formatPercent(currentTrade.return_pct / 100)})
              </span>
            </div>
            <div className={styles.tradeInfo}>
              <div className={styles.infoRow}>
                <span className={styles.infoLabel}>Entrada:</span>
                <span className={styles.infoValue}>
                  {formatNumber(currentTrade.entry_price)} @{' '}
                  {formatTimestamp(currentTrade.entry_time, timezone)}
                </span>
              </div>
              <div className={styles.infoRow}>
                <span className={styles.infoLabel}>Salida:</span>
                <span className={styles.infoValue}>
                  {formatNumber(currentTrade.exit_price)} @{' '}
                  {formatTimestamp(currentTrade.exit_time, timezone)}
                </span>
              </div>
              <div className={styles.infoRow}>
                <span className={styles.infoLabel}>Duración:</span>
                <span className={styles.infoValue}>
                  {formatDuration(calculateDurationHours(currentTrade.entry_time, currentTrade.exit_time))}
                  {' '}({calculateDurationHours(currentTrade.entry_time, currentTrade.exit_time).toFixed(1)}h)
                </span>
              </div>
              <div className={styles.infoRow}>
                <span className={styles.infoLabel}>Cantidad:</span>
                <span className={styles.infoValue}>{currentTrade.quantity}</span>
              </div>
              <div className={styles.infoRow}>
                <span className={styles.infoLabel}>Razón:</span>
                <span className={styles.infoValue}>{currentTrade.reason || 'N/A'}</span>
              </div>
              {/* Equity info */}
              {(currentTrade.entry_equity !== undefined || currentTrade.exit_equity !== undefined) && (
                <>
                  <div className={styles.infoRow}>
                    <span className={styles.infoLabel}>Equity Entrada:</span>
                    <span className={styles.infoValue}>{formatCurrency(currentTrade.entry_equity)}</span>
                  </div>
                  <div className={styles.infoRow}>
                    <span className={styles.infoLabel}>Equity Salida:</span>
                    <span className={styles.infoValue}>{formatCurrency(currentTrade.exit_equity)}</span>
                  </div>
                </>
              )}
              {/* Detalles de comisiones */}
              {currentTrade.commission_total !== undefined && (
                <>
                  <div className={styles.commissionDivider} />
                  <div className={styles.infoRow}>
                    <span className={styles.infoLabel}>Comisión Total:</span>
                    <span className={`${styles.infoValue} ${styles.commissionValue}`}>
                      -{formatNumber(currentTrade.commission_total)}
                    </span>
                  </div>
                  <div className={styles.commissionDetails}>
                    <div className={styles.commissionItem}>
                      <span className={styles.commissionLabel}>
                        Entrada ({currentTrade.commission_entry_type}):
                      </span>
                      <span className={styles.commissionAmount}>
                        -{formatNumber(currentTrade.commission_entry)}
                      </span>
                    </div>
                    <div className={styles.commissionItem}>
                      <span className={styles.commissionLabel}>
                        Salida ({currentTrade.commission_exit_type}):
                      </span>
                      <span className={styles.commissionAmount}>
                        -{formatNumber(currentTrade.commission_exit)}
                      </span>
                    </div>
                  </div>
                </>
              )}
              {/* Información de grupo consolidado */}
              {currentGroupInfo && (
                <>
                  <div className={styles.groupDivider} />
                  <div className={styles.groupInfo}>
                    <div className={styles.groupHeader}>
                      <span className={styles.groupTitle}>P&L CONSOLIDADO DEL GRUPO</span>
                      <span className={styles.groupBadge}>
                        {currentGroupInfo.totalParts} trades
                      </span>
                    </div>
                    <div className={styles.groupStats}>
                      <div className={styles.groupStatItem}>
                        <span className={styles.groupStatLabel}>P&L Total:</span>
                        <span className={`${styles.groupStatValue} ${
                          currentGroupInfo.totalPnl >= 0 ? styles.positive : styles.negative
                        }`}>
                          {currentGroupInfo.totalPnl >= 0 ? '+' : ''}
                          {formatNumber(currentGroupInfo.totalPnl)}
                        </span>
                      </div>
                      <div className={styles.groupStatItem}>
                        <span className={styles.groupStatLabel}>Retorno Total:</span>
                        <span className={`${styles.groupStatValue} ${
                          currentGroupInfo.totalReturnPct >= 0 ? styles.positive : styles.negative
                        }`}>
                          {currentGroupInfo.totalReturnPct >= 0 ? '+' : ''}
                          {currentGroupInfo.totalReturnPct.toFixed(2)}%
                        </span>
                      </div>
                      <div className={styles.groupStatItem}>
                        <span className={styles.groupStatLabel}>Cantidad Total:</span>
                        <span className={styles.groupStatValue}>
                          {currentGroupInfo.totalQuantity.toFixed(4)}
                        </span>
                      </div>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        ) : (
          <div className={styles.noTradeSelected}>
            Usa las flechas para navegar entre trades
          </div>
        )}
      </div>
    </div>
  );
}

export default TradeNavigatorPanel;
