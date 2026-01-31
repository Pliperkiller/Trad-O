import type { IndicatorConfig, IndicatorType } from '../../types';
import styles from './ActiveIndicatorsList.module.css';

interface ActiveIndicatorsListProps {
  indicators: IndicatorConfig[];
  onEdit: (indicator: IndicatorConfig) => void;
  onRemove: (id: string) => void;
  onToggleVisibility: (id: string) => void;
}

const TYPE_LABELS: Record<IndicatorType, string> = {
  ema: 'EMA',
  sma: 'SMA',
  rsi: 'RSI',
  macd: 'MACD',
  bollinger: 'BB',
  atr: 'ATR',
  stochastic: 'Stoch',
  vwma: 'VWMA',
  parabolicSar: 'PSAR',
  supertrend: 'ST',
  williamsR: 'W%R',
  adx: 'ADX',
  keltnerChannels: 'KC',
  donchianChannels: 'DC',
  volume: 'VOL',
  vwap: 'VWAP',
  obv: 'OBV',
  cmf: 'CMF',
  mfi: 'MFI',
  ichimoku: 'Ichi',
  pivotPoints: 'PP',
  probMinimo: 'PMin',
  probMaximo: 'PMax',
};

function formatParams(type: IndicatorType, params: Record<string, number | string>): string {
  switch (type) {
    case 'ema':
    case 'sma':
    case 'vwma':
    case 'rsi':
    case 'atr':
    case 'williamsR':
    case 'adx':
    case 'donchianChannels':
    case 'cmf':
    case 'mfi':
      return `(${params.period})`;
    case 'macd':
      return `(${params.fast},${params.slow},${params.signal})`;
    case 'bollinger':
      return `(${params.period},${params.stdDev})`;
    case 'stochastic':
      return `(${params.period},${params.smoothK},${params.smoothD})`;
    case 'parabolicSar':
      return `(${params.afStart},${params.afIncrement},${params.afMax})`;
    case 'supertrend':
      return `(${params.period},${params.multiplier})`;
    case 'keltnerChannels':
      return `(${params.period},${params.atrPeriod},${params.multiplier})`;
    case 'ichimoku':
      return `(${params.tenkanPeriod},${params.kijunPeriod})`;
    case 'pivotPoints':
      return `(${params.method})`;
    case 'vwap':
    case 'obv':
      return '';
    default:
      return '';
  }
}

export function ActiveIndicatorsList({
  indicators,
  onEdit,
  onRemove,
  onToggleVisibility,
}: ActiveIndicatorsListProps) {
  if (indicators.length === 0) return null;

  return (
    <div className={styles.list}>
      {indicators.map((ind) => {
        const label = ind.backtestLabel || TYPE_LABELS[ind.type];
        const isBacktest = ind.fromBacktest === true;

        return (
          <div
            key={ind.id}
            className={`${styles.item} ${isBacktest ? styles.backtestItem : ''}`}
            data-visible={ind.visible}
          >
            <div
              className={styles.colorDot}
              style={{ backgroundColor: ind.color }}
            />
            {isBacktest && (
              <span className={styles.backtestBadge} title="Indicador de estrategia">
                E
              </span>
            )}
            <span
              className={styles.label}
              onClick={() => onEdit(ind)}
              title="Click para editar parametros"
            >
              {label}{formatParams(ind.type, ind.params)}
            </span>
            <div className={styles.actions}>
              <button
                className={styles.actionButton}
                onClick={() => onToggleVisibility(ind.id)}
                title={ind.visible ? 'Ocultar' : 'Mostrar'}
              >
                {ind.visible ? '👁' : '👁‍🗨'}
              </button>
              <button
                className={styles.actionButton}
                onClick={() => onEdit(ind)}
                title="Editar"
              >
                ✏️
              </button>
              <button
                className={styles.actionButton}
                onClick={() => onRemove(ind.id)}
                title="Eliminar"
              >
                ×
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
}
