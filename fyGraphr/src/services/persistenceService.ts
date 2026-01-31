import type { ChartConfig, OHLCVData, MarkerAnnotation, TradeMarkerType } from '../types';

const STORAGE_KEY_PREFIX = 'fygraphr_';

// LocalStorage fallback para navegador
function getStorageKey(symbol: string, timeframe: string): string {
  return `${STORAGE_KEY_PREFIX}${symbol}_${timeframe}`.replace(/[^a-zA-Z0-9_]/g, '_');
}

export function saveConfigToLocalStorage(config: ChartConfig): void {
  const key = getStorageKey(config.symbol || 'default', config.timeframe);
  try {
    localStorage.setItem(key, JSON.stringify(config));
  } catch (e) {
    console.error('Failed to save config to localStorage:', e);
  }
}

export function loadConfigFromLocalStorage(
  symbol: string,
  timeframe: string
): ChartConfig | null {
  const key = getStorageKey(symbol || 'default', timeframe);
  try {
    const stored = localStorage.getItem(key);
    if (stored) {
      return JSON.parse(stored) as ChartConfig;
    }
  } catch (e) {
    console.error('Failed to load config from localStorage:', e);
  }
  return null;
}

export function listSavedConfigs(): string[] {
  const configs: string[] = [];
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key?.startsWith(STORAGE_KEY_PREFIX)) {
        configs.push(key.replace(STORAGE_KEY_PREFIX, ''));
      }
    }
  } catch (e) {
    console.error('Failed to list configs:', e);
  }
  return configs;
}

export function deleteConfig(symbol: string, timeframe: string): void {
  const key = getStorageKey(symbol, timeframe);
  try {
    localStorage.removeItem(key);
  } catch (e) {
    console.error('Failed to delete config:', e);
  }
}

// Export config como archivo JSON
export function exportConfigAsFile(config: ChartConfig): void {
  const blob = new Blob([JSON.stringify(config, null, 2)], {
    type: 'application/json',
  });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${config.symbol || 'chart'}_${config.timeframe}_config.json`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// Import config desde archivo JSON
export async function importConfigFromFile(file: File): Promise<ChartConfig> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = (e) => {
      try {
        const config = JSON.parse(e.target?.result as string) as ChartConfig;
        if (!config.version) {
          throw new Error('Invalid config file: missing version');
        }
        resolve(config);
      } catch (error) {
        reject(new Error(`Failed to parse config file: ${(error as Error).message}`));
      }
    };
    reader.onerror = () => reject(new Error('Failed to read file'));
    reader.readAsText(file);
  });
}

// Validar estructura de config
export function validateConfig(config: unknown): config is ChartConfig {
  if (!config || typeof config !== 'object') return false;
  const c = config as Record<string, unknown>;
  return (
    typeof c.version === 'string' &&
    typeof c.timeframe === 'string' &&
    (c.theme === 'dark' || c.theme === 'light') &&
    Array.isArray(c.indicators) &&
    typeof c.annotations === 'object'
  );
}

// Migrar config de versión antigua si es necesario
export function migrateConfig(config: ChartConfig): ChartConfig {
  // Por ahora solo tenemos v1.0.0
  if (!config.version) {
    config.version = '1.0.0';
  }
  if (!config.annotations) {
    config.annotations = { lines: [], markers: [], rectangles: [], texts: [] };
  } else {
    // Ensure all annotation arrays exist
    if (!config.annotations.markers) config.annotations.markers = [];
    if (!config.annotations.rectangles) config.annotations.rectangles = [];
    if (!config.annotations.lines) config.annotations.lines = [];
    if (!config.annotations.texts) config.annotations.texts = [];
  }
  if (!config.indicators) {
    config.indicators = [];
  }
  return config;
}

// Export OHLCV data with trade markers as CSV
export function exportOHLCVWithMarkersAsCSV(
  data: OHLCVData[],
  markers: MarkerAnnotation[],
  filename: string
): void {
  // Create a map of timestamps to marker types for quick lookup
  const markerMap = new Map<string | number, TradeMarkerType>();
  for (const marker of markers) {
    if (marker.tradeType) {
      // Normalize timestamp to match data format (Time can be number or string)
      const timeKey = typeof marker.time === 'object' ? JSON.stringify(marker.time) : marker.time;
      markerMap.set(timeKey, marker.tradeType);
    }
  }

  // Generate CSV content
  const headers = ['timestamp', 'open', 'high', 'low', 'close', 'volume', 'marker'];
  const rows = data.map((candle) => {
    // Try both the raw timestamp and normalized key
    const timeKey = typeof candle.timestamp === 'object' ? JSON.stringify(candle.timestamp) : candle.timestamp;
    const markerType = markerMap.get(timeKey) || markerMap.get(candle.timestamp) || '';
    return [
      candle.timestamp,
      candle.open,
      candle.high,
      candle.low,
      candle.close,
      candle.volume ?? '',
      markerType,
    ].join(',');
  });

  const csvContent = [headers.join(','), ...rows].join('\n');

  // Download the file
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
