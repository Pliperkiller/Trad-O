import { useState, useCallback, useEffect, useMemo } from 'react';
import {
  getExchanges,
  getExchangeInfo,
  getSymbols,
  getSymbolsCatalog,
  type ExchangesResponse,
  type ExchangeInfo,
  type SymbolsCatalogResponse,
} from './apiClient';

/**
 * Estado del hook useExchanges
 */
interface UseExchangesState {
  // Lista de exchanges
  exchanges: string[];
  exchangesByCategory: ExchangesResponse['by_category'] | null;
  configuredExchanges: string[];

  // Exchange seleccionado
  selectedExchange: string | null;
  exchangeInfo: ExchangeInfo | null;

  // Simbolos del exchange seleccionado
  symbols: string[];
  symbolsCatalog: SymbolsCatalogResponse | null;
  symbolsLoading: boolean;

  // Estado general
  isLoading: boolean;
  error: string | null;
}

/**
 * Acciones del hook
 */
interface UseExchangesActions {
  // Cargar exchanges
  loadExchanges: () => Promise<void>;

  // Seleccionar exchange
  selectExchange: (exchangeId: string) => Promise<void>;

  // Buscar simbolos
  searchSymbols: (query: string) => string[];

  // Limpiar seleccion
  clearSelection: () => void;
}

type UseExchangesReturn = UseExchangesState & UseExchangesActions;

interface UseExchangesOptions {
  autoLoad?: boolean;
  defaultExchange?: string;
}

/**
 * Hook para gestionar exchanges y simbolos desde Trad-loop API
 *
 * @example
 * ```tsx
 * const {
 *   exchanges,
 *   selectedExchange,
 *   symbols,
 *   selectExchange,
 *   searchSymbols,
 * } = useExchanges({ autoLoad: true });
 *
 * // Seleccionar exchange
 * await selectExchange('binance');
 *
 * // Buscar simbolos
 * const results = searchSymbols('BTC');
 * ```
 */
export function useExchanges(options: UseExchangesOptions = {}): UseExchangesReturn {
  const { autoLoad = false, defaultExchange } = options;

  // Estado
  const [exchanges, setExchanges] = useState<string[]>([]);
  const [exchangesByCategory, setExchangesByCategory] =
    useState<ExchangesResponse['by_category'] | null>(null);
  const [configuredExchanges, setConfiguredExchanges] = useState<string[]>([]);
  const [selectedExchange, setSelectedExchange] = useState<string | null>(null);
  const [exchangeInfo, setExchangeInfo] = useState<ExchangeInfo | null>(null);
  const [symbols, setSymbols] = useState<string[]>([]);
  const [symbolsCatalog, setSymbolsCatalog] = useState<SymbolsCatalogResponse | null>(null);
  const [symbolsLoading, setSymbolsLoading] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  /**
   * Cargar lista de exchanges
   */
  const loadExchanges = useCallback(async (): Promise<void> => {
    setIsLoading(true);
    setError(null);

    try {
      const data = await getExchanges();
      setExchanges(data.exchanges);
      setExchangesByCategory(data.by_category);
      setConfiguredExchanges(data.configured);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Error al cargar exchanges';
      setError(message);
      console.error('Error loading exchanges:', err);
    } finally {
      setIsLoading(false);
    }
  }, []);

  /**
   * Seleccionar un exchange y cargar su informacion y simbolos
   */
  const selectExchange = useCallback(async (exchangeId: string): Promise<void> => {
    setSelectedExchange(exchangeId);
    setSymbolsLoading(true);
    setError(null);

    try {
      // Cargar info, simbolos y catalogo en paralelo
      const [info, symbolsData, catalog] = await Promise.all([
        getExchangeInfo(exchangeId),
        getSymbols(exchangeId),
        getSymbolsCatalog(exchangeId),
      ]);

      setExchangeInfo(info);
      setSymbols(symbolsData.symbols);
      setSymbolsCatalog(catalog);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Error al cargar exchange';
      setError(message);
      console.error('Error loading exchange:', err);
    } finally {
      setSymbolsLoading(false);
    }
  }, []);

  /**
   * Buscar simbolos por query
   */
  const searchSymbols = useCallback(
    (query: string): string[] => {
      if (!query.trim()) return symbols.slice(0, 50); // Primeros 50 si no hay query

      const normalizedQuery = query.toUpperCase();
      return symbols
        .filter((s) => s.toUpperCase().includes(normalizedQuery))
        .slice(0, 50); // Limitar resultados
    },
    [symbols]
  );

  /**
   * Limpiar seleccion
   */
  const clearSelection = useCallback(() => {
    setSelectedExchange(null);
    setExchangeInfo(null);
    setSymbols([]);
    setSymbolsCatalog(null);
    setError(null);
  }, []);

  // Auto-cargar exchanges al montar
  useEffect(() => {
    if (autoLoad) {
      loadExchanges();
    }
  }, [autoLoad, loadExchanges]);

  // Seleccionar exchange por defecto despues de cargar
  useEffect(() => {
    if (defaultExchange && exchanges.length > 0 && !selectedExchange) {
      if (exchanges.includes(defaultExchange)) {
        selectExchange(defaultExchange);
      }
    }
  }, [defaultExchange, exchanges, selectedExchange, selectExchange]);

  return {
    // Estado
    exchanges,
    exchangesByCategory,
    configuredExchanges,
    selectedExchange,
    exchangeInfo,
    symbols,
    symbolsCatalog,
    symbolsLoading,
    isLoading,
    error,

    // Acciones
    loadExchanges,
    selectExchange,
    searchSymbols,
    clearSelection,
  };
}

/**
 * Hook simplificado para obtener exchanges populares
 */
export function usePopularExchanges(): string[] {
  return useMemo(
    () => [
      // Spot
      'binance',
      'coinbase',
      'kraken',
      'bybit',
      'okx',
      'kucoin',
      'bitfinex',
      'gateio',
      'huobi',
      'bitget',
      // Futuros
      'binanceusdm',
      'binancecoinm',
    ],
    []
  );
}
