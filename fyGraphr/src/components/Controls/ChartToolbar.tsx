import { useRef } from 'react';
import type { IndicatorType, Theme } from '../../types';
import { IndicatorDropdown } from './IndicatorDropdown';
import styles from './Controls.module.css';

interface ChartToolbarProps {
  symbol: string;
  onFileLoad: (file: File) => void;
  onIndicatorAdd: (type: IndicatorType) => void;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onFitContent: () => void;
  onExportOHLCV?: () => void;
  theme: Theme;
  onThemeChange: (theme: Theme) => void;
  onToggleTrades?: () => void;
  tradesActive?: boolean;
  tradesCount?: number;
}


export function ChartToolbar({
  symbol,
  onFileLoad,
  onIndicatorAdd,
  onZoomIn,
  onZoomOut,
  onFitContent,
  onExportOHLCV,
  theme,
  onThemeChange,
  onToggleTrades,
  tradesActive,
  tradesCount,
}: ChartToolbarProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      onFileLoad(file);
      e.target.value = '';
    }
  };

  return (
    <div className={styles.toolbar}>
      <div className={styles.section}>
        <input
          ref={fileInputRef}
          type="file"
          accept=".csv"
          onChange={handleFileChange}
          className={styles.hiddenInput}
        />
        <button
          className={styles.button}
          onClick={() => fileInputRef.current?.click()}
          title="Cargar CSV"
        >
          Cargar CSV
        </button>
        {onExportOHLCV && (
          <button
            className={styles.button}
            onClick={onExportOHLCV}
            title="Descargar datos OHLCV con marcadores"
          >
            Descargar Velas
          </button>
        )}
        {symbol && <span className={styles.symbol}>{symbol}</span>}
      </div>

      <div className={styles.section}>
        <IndicatorDropdown onIndicatorAdd={onIndicatorAdd} />
      </div>

      <div className={styles.section}>
        <button className={styles.iconButton} onClick={onZoomIn} title="Zoom In">
          +
        </button>
        <button className={styles.iconButton} onClick={onZoomOut} title="Zoom Out">
          −
        </button>
        <button className={styles.iconButton} onClick={onFitContent} title="Ajustar">
          ⊡
        </button>
      </div>

      <div className={styles.section}>
        <button
          className={styles.button}
          onClick={() => onThemeChange(theme === 'dark' ? 'light' : 'dark')}
          title="Cambiar tema"
        >
          {theme === 'dark' ? 'Claro' : 'Oscuro'}
        </button>
      </div>

      {onToggleTrades && (
        <div className={styles.section}>
          <button
            className={`${styles.button} ${tradesActive ? styles.active : ''}`}
            onClick={onToggleTrades}
            title="Ver trades de Trad-loop"
          >
            Trades{tradesCount ? ` (${tradesCount})` : ''}
          </button>
        </div>
      )}
    </div>
  );
}
