/**
 * Hook for ML-based probability indicators.
 *
 * These indicators require async API calls to the backend where
 * Random Forest models predict local minima and maxima probabilities.
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import type { OHLCVData, IndicatorConfig, IndicatorResult } from '../types';
import { fetchMLProbabilities, type MLProbabilityResult } from '../services/mlIndicators';

export interface MLIndicatorData {
  id: string;
  type: 'probMinimo' | 'probMaximo';
  data: IndicatorResult[];
  color: string;
}

export interface UseMLIndicatorsResult {
  mlIndicators: MLIndicatorData[];
  loading: boolean;
  error: string | null;
  refetch: () => void;
}

/**
 * Hook to fetch and manage ML probability indicators.
 *
 * @param data OHLCV data array
 * @param indicators Array of indicator configurations
 * @returns Object with mlIndicators array, loading state, error, and refetch function
 */
export function useMLIndicators(
  data: OHLCVData[],
  indicators: IndicatorConfig[]
): UseMLIndicatorsResult {
  const [mlData, setMlData] = useState<MLProbabilityResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Track which ML indicators are visible
  const mlIndicatorConfigs = indicators.filter(
    (ind) => ind.visible && (ind.type === 'probMinimo' || ind.type === 'probMaximo')
  );
  const hasMLIndicators = mlIndicatorConfigs.length > 0;

  // Ref to track last fetched data length to avoid unnecessary refetches
  const lastDataLength = useRef<number>(0);
  const lastDataTimestamp = useRef<string | number | null>(null);

  const doFetch = useCallback(async () => {
    if (!hasMLIndicators || data.length === 0) {
      setMlData(null);
      return;
    }

    // Check if data has actually changed
    const currentLastTimestamp = data[data.length - 1]?.timestamp;
    if (
      data.length === lastDataLength.current &&
      currentLastTimestamp === lastDataTimestamp.current
    ) {
      // Data hasn't changed, skip fetch
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const result = await fetchMLProbabilities(data);
      setMlData(result);
      lastDataLength.current = data.length;
      lastDataTimestamp.current = currentLastTimestamp;
    } catch (err) {
      console.error('Error fetching ML probabilities:', err);
      setError(err instanceof Error ? err.message : 'Failed to fetch ML probabilities');
      setMlData(null);
    } finally {
      setLoading(false);
    }
  }, [data, hasMLIndicators]);

  // Fetch when data or ML indicator visibility changes
  useEffect(() => {
    doFetch();
  }, [doFetch]);

  // Build the indicator data array for visible ML indicators
  const mlIndicators: MLIndicatorData[] = mlIndicatorConfigs
    .map((config) => {
      if (!mlData) {
        return {
          id: config.id,
          type: config.type as 'probMinimo' | 'probMaximo',
          data: [] as IndicatorResult[],
          color: config.color || (config.type === 'probMinimo' ? '#4CAF50' : '#F44336'),
        };
      }

      const indicatorData =
        config.type === 'probMinimo' ? mlData.probMinimo : mlData.probMaximo;

      return {
        id: config.id,
        type: config.type as 'probMinimo' | 'probMaximo',
        data: indicatorData,
        color: config.color || (config.type === 'probMinimo' ? '#4CAF50' : '#F44336'),
      };
    });

  return {
    mlIndicators,
    loading,
    error,
    refetch: doFetch,
  };
}

/**
 * Check if an indicator type is an ML indicator.
 */
export function isMLIndicatorType(type: string): type is 'probMinimo' | 'probMaximo' {
  return type === 'probMinimo' || type === 'probMaximo';
}
