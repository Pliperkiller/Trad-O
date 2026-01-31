import { useState, useEffect } from 'react';
import type { IndicatorType, IndicatorConfig } from '../../types';
import { INDICATOR_DEFAULTS, DEFAULT_INDICATOR_COLORS, INDICATOR_REGISTRY } from '../../types';
import styles from './IndicatorConfigModal.module.css';

interface IndicatorConfigModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSave: (config: Omit<IndicatorConfig, 'id'>) => void;
  indicatorType: IndicatorType | null;
  editingIndicator?: IndicatorConfig | null;
}

const INDICATOR_LABELS: Record<IndicatorType, string> = {
  // Existentes
  ema: 'EMA (Media Movil Exponencial)',
  sma: 'SMA (Media Movil Simple)',
  rsi: 'RSI (Indice de Fuerza Relativa)',
  macd: 'MACD',
  bollinger: 'Bandas de Bollinger',
  atr: 'ATR (Average True Range)',
  stochastic: 'Estocastico',
  // Nuevos - Trend
  vwma: 'VWMA (Media Movil Ponderada por Volumen)',
  parabolicSar: 'Parabolic SAR',
  supertrend: 'Supertrend',
  // Nuevos - Momentum
  williamsR: 'Williams %R',
  adx: 'ADX (Average Directional Index)',
  // Nuevos - Volatility
  keltnerChannels: 'Canales de Keltner',
  donchianChannels: 'Canales de Donchian',
  // Nuevos - Volume
  volume: 'Volumen',
  vwap: 'VWAP',
  obv: 'OBV (On-Balance Volume)',
  cmf: 'CMF (Chaikin Money Flow)',
  mfi: 'MFI (Money Flow Index)',
  // Nuevos - Complex
  ichimoku: 'Ichimoku Cloud',
  pivotPoints: 'Pivot Points',
  // ML-based
  probMinimo: 'Prob. Minimo Local (ML)',
  probMaximo: 'Prob. Maximo Local (ML)',
};

export function IndicatorConfigModal({
  isOpen,
  onClose,
  onSave,
  indicatorType,
  editingIndicator,
}: IndicatorConfigModalProps) {
  const [params, setParams] = useState<Record<string, number | string>>({});
  const [color, setColor] = useState('#2196F3');

  useEffect(() => {
    if (editingIndicator) {
      setParams(editingIndicator.params);
      setColor(editingIndicator.color || DEFAULT_INDICATOR_COLORS[editingIndicator.type]);
    } else if (indicatorType) {
      setParams({ ...INDICATOR_DEFAULTS[indicatorType] });
      setColor(DEFAULT_INDICATOR_COLORS[indicatorType]);
    }
  }, [indicatorType, editingIndicator]);

  if (!isOpen || !indicatorType) return null;

  const handleParamChange = (key: string, value: string) => {
    const numValue = parseFloat(value);
    if (key === 'sellThreshold') {
      if (!isNaN(numValue) && numValue >= 0) {
        setParams((prev) => ({ ...prev, [key]: numValue }));
      }
    } else if (key === 'method') {
      setParams((prev) => ({ ...prev, [key]: value }));
    } else {
      if (!isNaN(numValue) && numValue > 0) {
        setParams((prev) => ({ ...prev, [key]: numValue }));
      }
    }
  };

  const handleSave = () => {
    const metadata = INDICATOR_REGISTRY.find((m) => m.type === indicatorType);
    onSave({
      type: indicatorType,
      params,
      visible: true,
      color,
      location: metadata?.location || 'panel',
    });
    onClose();
  };

  const renderParams = () => {
    switch (indicatorType) {
      case 'ema':
      case 'sma':
      case 'vwma':
        return (
          <div className={styles.field}>
            <label>Periodo</label>
            <input
              type="number"
              value={params.period || ''}
              onChange={(e) => handleParamChange('period', e.target.value)}
              min="1"
              max="500"
            />
          </div>
        );

      case 'rsi':
        return (
          <>
            <div className={styles.field}>
              <label>Periodo</label>
              <input
                type="number"
                value={params.period || ''}
                onChange={(e) => handleParamChange('period', e.target.value)}
                min="1"
                max="100"
              />
            </div>
            <div className={styles.field}>
              <label>Sobrecompra</label>
              <input
                type="number"
                value={params.overbought || 70}
                onChange={(e) => handleParamChange('overbought', e.target.value)}
                min="50"
                max="100"
              />
            </div>
            <div className={styles.field}>
              <label>Sobreventa</label>
              <input
                type="number"
                value={params.oversold || 30}
                onChange={(e) => handleParamChange('oversold', e.target.value)}
                min="0"
                max="50"
              />
            </div>
            <div className={styles.field}>
              <label>Sell Threshold (0 = deshabilitado)</label>
              <input
                type="number"
                value={params.sellThreshold ?? 80}
                onChange={(e) => handleParamChange('sellThreshold', e.target.value)}
                min="0"
                max="100"
              />
              <small className={styles.hint}>Linea punteada opcional para senal de venta</small>
            </div>
          </>
        );

      case 'macd':
        return (
          <>
            <div className={styles.field}>
              <label>Periodo Rapido</label>
              <input
                type="number"
                value={params.fast || ''}
                onChange={(e) => handleParamChange('fast', e.target.value)}
                min="1"
                max="100"
              />
            </div>
            <div className={styles.field}>
              <label>Periodo Lento</label>
              <input
                type="number"
                value={params.slow || ''}
                onChange={(e) => handleParamChange('slow', e.target.value)}
                min="1"
                max="200"
              />
            </div>
            <div className={styles.field}>
              <label>Senal</label>
              <input
                type="number"
                value={params.signal || ''}
                onChange={(e) => handleParamChange('signal', e.target.value)}
                min="1"
                max="100"
              />
            </div>
          </>
        );

      case 'bollinger':
        return (
          <>
            <div className={styles.field}>
              <label>Periodo</label>
              <input
                type="number"
                value={params.period || ''}
                onChange={(e) => handleParamChange('period', e.target.value)}
                min="1"
                max="200"
              />
            </div>
            <div className={styles.field}>
              <label>Desviacion Estandar</label>
              <input
                type="number"
                value={params.stdDev || ''}
                onChange={(e) => handleParamChange('stdDev', e.target.value)}
                min="0.5"
                max="5"
                step="0.1"
              />
            </div>
          </>
        );

      case 'atr':
      case 'williamsR':
      case 'adx':
      case 'donchianChannels':
      case 'cmf':
      case 'mfi':
        return (
          <div className={styles.field}>
            <label>Periodo</label>
            <input
              type="number"
              value={params.period || ''}
              onChange={(e) => handleParamChange('period', e.target.value)}
              min="1"
              max="100"
            />
          </div>
        );

      case 'stochastic':
        return (
          <>
            <div className={styles.field}>
              <label>Periodo %K</label>
              <input
                type="number"
                value={params.period || ''}
                onChange={(e) => handleParamChange('period', e.target.value)}
                min="1"
                max="100"
              />
            </div>
            <div className={styles.field}>
              <label>Suavizado %K</label>
              <input
                type="number"
                value={params.smoothK || ''}
                onChange={(e) => handleParamChange('smoothK', e.target.value)}
                min="1"
                max="20"
              />
            </div>
            <div className={styles.field}>
              <label>Suavizado %D</label>
              <input
                type="number"
                value={params.smoothD || ''}
                onChange={(e) => handleParamChange('smoothD', e.target.value)}
                min="1"
                max="20"
              />
            </div>
          </>
        );

      case 'parabolicSar':
        return (
          <>
            <div className={styles.field}>
              <label>AF Inicial</label>
              <input
                type="number"
                value={params.afStart || 0.02}
                onChange={(e) => handleParamChange('afStart', e.target.value)}
                min="0.01"
                max="0.1"
                step="0.01"
              />
            </div>
            <div className={styles.field}>
              <label>AF Incremento</label>
              <input
                type="number"
                value={params.afIncrement || 0.02}
                onChange={(e) => handleParamChange('afIncrement', e.target.value)}
                min="0.01"
                max="0.1"
                step="0.01"
              />
            </div>
            <div className={styles.field}>
              <label>AF Maximo</label>
              <input
                type="number"
                value={params.afMax || 0.2}
                onChange={(e) => handleParamChange('afMax', e.target.value)}
                min="0.1"
                max="0.5"
                step="0.01"
              />
            </div>
          </>
        );

      case 'supertrend':
        return (
          <>
            <div className={styles.field}>
              <label>Periodo ATR</label>
              <input
                type="number"
                value={params.period || 10}
                onChange={(e) => handleParamChange('period', e.target.value)}
                min="1"
                max="50"
              />
            </div>
            <div className={styles.field}>
              <label>Multiplicador</label>
              <input
                type="number"
                value={params.multiplier || 3}
                onChange={(e) => handleParamChange('multiplier', e.target.value)}
                min="0.5"
                max="10"
                step="0.1"
              />
            </div>
          </>
        );

      case 'keltnerChannels':
        return (
          <>
            <div className={styles.field}>
              <label>Periodo EMA</label>
              <input
                type="number"
                value={params.period || 20}
                onChange={(e) => handleParamChange('period', e.target.value)}
                min="1"
                max="100"
              />
            </div>
            <div className={styles.field}>
              <label>Periodo ATR</label>
              <input
                type="number"
                value={params.atrPeriod || 10}
                onChange={(e) => handleParamChange('atrPeriod', e.target.value)}
                min="1"
                max="50"
              />
            </div>
            <div className={styles.field}>
              <label>Multiplicador</label>
              <input
                type="number"
                value={params.multiplier || 2}
                onChange={(e) => handleParamChange('multiplier', e.target.value)}
                min="0.5"
                max="5"
                step="0.1"
              />
            </div>
          </>
        );

      case 'vwap':
      case 'obv':
        return (
          <p className={styles.hint}>Este indicador no requiere configuracion adicional.</p>
        );

      case 'ichimoku':
        return (
          <>
            <div className={styles.field}>
              <label>Tenkan (Conversion)</label>
              <input
                type="number"
                value={params.tenkanPeriod || 9}
                onChange={(e) => handleParamChange('tenkanPeriod', e.target.value)}
                min="1"
                max="50"
              />
            </div>
            <div className={styles.field}>
              <label>Kijun (Base)</label>
              <input
                type="number"
                value={params.kijunPeriod || 26}
                onChange={(e) => handleParamChange('kijunPeriod', e.target.value)}
                min="1"
                max="100"
              />
            </div>
            <div className={styles.field}>
              <label>Senkou B</label>
              <input
                type="number"
                value={params.senkouBPeriod || 52}
                onChange={(e) => handleParamChange('senkouBPeriod', e.target.value)}
                min="1"
                max="200"
              />
            </div>
            <div className={styles.field}>
              <label>Desplazamiento</label>
              <input
                type="number"
                value={params.displacement || 26}
                onChange={(e) => handleParamChange('displacement', e.target.value)}
                min="1"
                max="100"
              />
            </div>
          </>
        );

      case 'pivotPoints':
        return (
          <div className={styles.field}>
            <label>Metodo</label>
            <select
              value={params.method || 'classic'}
              onChange={(e) => handleParamChange('method', e.target.value)}
              className={styles.select}
            >
              <option value="classic">Clasico</option>
              <option value="fibonacci">Fibonacci</option>
              <option value="woodie">Woodie</option>
              <option value="camarilla">Camarilla</option>
            </select>
          </div>
        );

      case 'probMinimo':
        return (
          <div className={styles.field}>
            <label>Threshold (%)</label>
            <input
              type="number"
              value={params.threshold || 80}
              onChange={(e) => handleParamChange('threshold', e.target.value)}
              min="50"
              max="100"
            />
            <small className={styles.hint}>Senal de compra cuando prob &gt; threshold</small>
          </div>
        );

      case 'probMaximo':
        return (
          <div className={styles.field}>
            <label>Threshold (%)</label>
            <input
              type="number"
              value={params.threshold || 75}
              onChange={(e) => handleParamChange('threshold', e.target.value)}
              min="50"
              max="100"
            />
            <small className={styles.hint}>Senal de venta cuando prob &gt; threshold</small>
          </div>
        );

      default:
        return null;
    }
  };

  return (
    <div className={styles.overlay} onClick={onClose}>
      <div className={styles.modal} onClick={(e) => e.stopPropagation()}>
        <div className={styles.header}>
          <h3>{editingIndicator ? 'Editar' : 'Agregar'} {INDICATOR_LABELS[indicatorType]}</h3>
          <button className={styles.closeButton} onClick={onClose}>x</button>
        </div>

        <div className={styles.content}>
          {renderParams()}

          <div className={styles.field}>
            <label>Color</label>
            <div className={styles.colorInput}>
              <input
                type="color"
                value={color}
                onChange={(e) => setColor(e.target.value)}
              />
              <span>{color}</span>
            </div>
          </div>
        </div>

        <div className={styles.footer}>
          <button className={styles.cancelButton} onClick={onClose}>
            Cancelar
          </button>
          <button className={styles.saveButton} onClick={handleSave}>
            {editingIndicator ? 'Guardar' : 'Agregar'}
          </button>
        </div>
      </div>
    </div>
  );
}
