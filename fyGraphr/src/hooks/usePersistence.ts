import { useCallback, useEffect, useRef } from 'react';
import type { ChartConfig } from '../types';
import {
  saveConfigToLocalStorage,
  loadConfigFromLocalStorage,
  exportConfigAsFile,
  importConfigFromFile,
  migrateConfig,
} from '../services/persistenceService';

interface UsePersistenceOptions {
  autoSave?: boolean;
  autoSaveInterval?: number;
  symbol?: string;
  timeframe?: string;
}

interface UsePersistenceResult {
  save: (config: ChartConfig) => void;
  load: () => ChartConfig | null;
  exportConfig: (config: ChartConfig) => void;
  importConfig: (file: File) => Promise<ChartConfig>;
}

export function usePersistence(options: UsePersistenceOptions = {}): UsePersistenceResult {
  const {
    autoSave = true,
    autoSaveInterval = 5000,
    symbol = 'default',
    timeframe = '1h',
  } = options;

  const lastSavedRef = useRef<string>('');
  const pendingConfigRef = useRef<ChartConfig | null>(null);

  // Auto-guardar periódicamente
  useEffect(() => {
    if (!autoSave) return;

    const interval = setInterval(() => {
      if (pendingConfigRef.current) {
        const configStr = JSON.stringify(pendingConfigRef.current);
        if (configStr !== lastSavedRef.current) {
          saveConfigToLocalStorage(pendingConfigRef.current);
          lastSavedRef.current = configStr;
        }
      }
    }, autoSaveInterval);

    return () => clearInterval(interval);
  }, [autoSave, autoSaveInterval]);

  const save = useCallback((config: ChartConfig) => {
    pendingConfigRef.current = config;
    // Guardar inmediatamente también
    saveConfigToLocalStorage(config);
    lastSavedRef.current = JSON.stringify(config);
  }, []);

  const load = useCallback(() => {
    const config = loadConfigFromLocalStorage(symbol, timeframe);
    if (config) {
      return migrateConfig(config);
    }
    return null;
  }, [symbol, timeframe]);

  const exportConfig = useCallback((config: ChartConfig) => {
    exportConfigAsFile(config);
  }, []);

  const importConfig = useCallback(async (file: File) => {
    const config = await importConfigFromFile(file);
    return migrateConfig(config);
  }, []);

  return {
    save,
    load,
    exportConfig,
    importConfig,
  };
}
