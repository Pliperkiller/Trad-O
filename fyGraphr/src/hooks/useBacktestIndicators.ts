/**
 * Hook for managing backtest-derived indicators
 *
 * When a backtest is executed, this hook extracts indicator configurations
 * from the strategy parameters and makes them available for chart rendering.
 */

import { useState, useEffect, useMemo, useCallback } from 'react';
import type { IndicatorConfig, OHLCVData } from '../types';
import { extractIndicatorsFromParams } from '../utils/strategyIndicatorMapper';
import { useIndicators, type IndicatorData } from './useIndicators';

export interface UseBacktestIndicatorsOptions {
  /** Strategy parameters from backtest */
  strategyParams?: Record<string, number | string | boolean> | null;
  /** OHLCV data for indicator calculation */
  ohlcvData: OHLCVData[];
  /** Whether to auto-show backtest indicators */
  autoShow?: boolean;
}

export interface UseBacktestIndicatorsReturn {
  /** Indicator configurations derived from strategy params */
  indicatorConfigs: IndicatorConfig[];
  /** Calculated indicator data ready for rendering */
  calculatedIndicators: IndicatorData[];
  /** Whether there are any backtest indicators */
  hasBacktestIndicators: boolean;
  /** Toggle visibility of backtest indicators */
  toggleBacktestIndicators: () => void;
  /** Whether backtest indicators are visible */
  isVisible: boolean;
  /** Clear all backtest indicators */
  clearBacktestIndicators: () => void;
}

export function useBacktestIndicators({
  strategyParams,
  ohlcvData,
  autoShow = true,
}: UseBacktestIndicatorsOptions): UseBacktestIndicatorsReturn {
  const [isVisible, setIsVisible] = useState(autoShow);
  const [cachedConfigs, setCachedConfigs] = useState<IndicatorConfig[]>([]);

  // Extract indicator configs from strategy parameters
  useEffect(() => {
    if (strategyParams && Object.keys(strategyParams).length > 0) {
      const configs = extractIndicatorsFromParams(strategyParams);
      setCachedConfigs(configs);
      if (autoShow) {
        setIsVisible(true);
      }
    }
  }, [strategyParams, autoShow]);

  // Apply visibility filter
  const visibleConfigs = useMemo(() => {
    if (!isVisible) return [];
    return cachedConfigs.map(config => ({
      ...config,
      visible: isVisible,
    }));
  }, [cachedConfigs, isVisible]);

  // Calculate indicators
  const calculatedIndicators = useIndicators(ohlcvData, visibleConfigs);

  // Toggle visibility
  const toggleBacktestIndicators = useCallback(() => {
    setIsVisible(prev => !prev);
  }, []);

  // Clear all backtest indicators
  const clearBacktestIndicators = useCallback(() => {
    setCachedConfigs([]);
    setIsVisible(false);
  }, []);

  return {
    indicatorConfigs: cachedConfigs,
    calculatedIndicators,
    hasBacktestIndicators: cachedConfigs.length > 0,
    toggleBacktestIndicators,
    isVisible,
    clearBacktestIndicators,
  };
}
