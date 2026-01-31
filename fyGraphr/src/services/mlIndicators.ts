/**
 * ML Indicators Service
 *
 * Provides functions to fetch ML-based probability indicators from the backend.
 * These indicators use trained Random Forest models to predict local minima and maxima.
 */

import type { Time } from 'lightweight-charts';
import { getApiBaseUrl, ApiError } from '../integrations/tradloop/apiClient';
import type { IndicatorResult } from '../types/indicators';
import type { OHLCVData } from '../types/ohlcv';

// ============ Types ============

interface MLProbabilityRequest {
  data: Array<{
    timestamp: string;
    open: number;
    high: number;
    low: number;
    close: number;
    volume: number;
  }>;
}

interface MLProbabilityResponse {
  prob_minimo: number[];
  prob_maximo: number[];
}

export interface MLProbabilityResult {
  probMinimo: IndicatorResult[];
  probMaximo: IndicatorResult[];
}

// ============ API Functions ============

/**
 * Fetch ML probability indicators from the backend.
 *
 * Uses trained Random Forest models to predict the probability that each bar
 * represents a local minimum or maximum.
 *
 * @param data OHLCV data array
 * @returns Promise with probMinimo and probMaximo indicator results (0-100%)
 *
 * @example
 * ```ts
 * const result = await fetchMLProbabilities(ohlcvData);
 * // result.probMinimo[i].value is the probability (0-100%) of local minimum at bar i
 * // result.probMaximo[i].value is the probability (0-100%) of local maximum at bar i
 * ```
 */
export async function fetchMLProbabilities(data: OHLCVData[]): Promise<MLProbabilityResult> {
  const apiBaseUrl = getApiBaseUrl();

  // Prepare request data
  const requestData: MLProbabilityRequest = {
    data: data.map((d) => ({
      timestamp: typeof d.timestamp === 'number'
        ? new Date(d.timestamp * 1000).toISOString()
        : String(d.timestamp),
      open: d.open,
      high: d.high,
      low: d.low,
      close: d.close,
      volume: d.volume ?? 0,
    })),
  };

  // Make API request
  const response = await fetch(`${apiBaseUrl}/api/v1/indicators/ml-probability`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(requestData),
  });

  if (!response.ok) {
    let detail: string | undefined;
    try {
      const errorData = await response.json();
      detail = errorData.detail;
    } catch {
      // If error can't be parsed, use status text
    }
    throw new ApiError(
      `Failed to fetch ML probabilities: ${response.status} ${response.statusText}`,
      response.status,
      detail
    );
  }

  const result: MLProbabilityResponse = await response.json();

  // Convert to IndicatorResult format with values scaled to 0-100%
  // Convert timestamp to Time format (lightweight-charts expects seconds for numeric timestamps)
  const toTime = (ts: string | number): Time => {
    if (typeof ts === 'number') {
      // If timestamp is in milliseconds, convert to seconds
      return (ts > 1e10 ? Math.floor(ts / 1000) : ts) as Time;
    }
    return ts as Time;
  };

  return {
    probMinimo: result.prob_minimo.map((value, i) => ({
      time: toTime(data[i].timestamp),
      value: value * 100, // Scale to 0-100%
    })),
    probMaximo: result.prob_maximo.map((value, i) => ({
      time: toTime(data[i].timestamp),
      value: value * 100, // Scale to 0-100%
    })),
  };
}

/**
 * Check if ML probability indicators are available.
 *
 * Makes a simple health check to verify the ML models are loaded.
 */
export async function isMLProbabilityAvailable(): Promise<boolean> {
  const apiBaseUrl = getApiBaseUrl();

  try {
    // Send minimal data to check if endpoint works
    const response = await fetch(`${apiBaseUrl}/api/v1/indicators/ml-probability`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        data: [{
          timestamp: new Date().toISOString(),
          open: 100, high: 100, low: 100, close: 100, volume: 1000
        }]
      }),
    });

    return response.ok;
  } catch {
    return false;
  }
}
