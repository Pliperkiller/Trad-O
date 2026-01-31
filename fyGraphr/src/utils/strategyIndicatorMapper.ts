/**
 * Maps strategy parameters to indicator configurations
 *
 * This utility extracts indicator information from backtest strategy parameters
 * and creates IndicatorConfig objects that can be displayed on the chart.
 */

import type { IndicatorConfig, IndicatorType } from '../types';

// Map of parameter name patterns to indicator types
const PARAM_PATTERNS: Array<{
  pattern: RegExp;
  type: IndicatorType;
  paramKey: string; // Key to use in indicator params
  label?: string; // Optional label for the indicator
}> = [
  // EMA patterns
  { pattern: /^ema_period$/i, type: 'ema', paramKey: 'period', label: 'EMA' },
  { pattern: /^ema_fast(_period)?$/i, type: 'ema', paramKey: 'period', label: 'EMA Rapida' },
  { pattern: /^ema_slow(_period)?$/i, type: 'ema', paramKey: 'period', label: 'EMA Lenta' },
  { pattern: /^ema_short(_period)?$/i, type: 'ema', paramKey: 'period', label: 'EMA Corta' },
  { pattern: /^ema_long(_period)?$/i, type: 'ema', paramKey: 'period', label: 'EMA Larga' },
  { pattern: /^fast_ema(_period)?$/i, type: 'ema', paramKey: 'period', label: 'EMA Rapida' },
  { pattern: /^slow_ema(_period)?$/i, type: 'ema', paramKey: 'period', label: 'EMA Lenta' },

  // SMA patterns
  { pattern: /^sma_period$/i, type: 'sma', paramKey: 'period', label: 'SMA' },
  { pattern: /^sma_fast(_period)?$/i, type: 'sma', paramKey: 'period', label: 'SMA Rapida' },
  { pattern: /^sma_slow(_period)?$/i, type: 'sma', paramKey: 'period', label: 'SMA Lenta' },
  { pattern: /^fast_sma(_period)?$/i, type: 'sma', paramKey: 'period', label: 'SMA Rapida' },
  { pattern: /^slow_sma(_period)?$/i, type: 'sma', paramKey: 'period', label: 'SMA Lenta' },

  // RSI patterns
  { pattern: /^rsi_period$/i, type: 'rsi', paramKey: 'period', label: 'RSI' },
  { pattern: /^rsi_length$/i, type: 'rsi', paramKey: 'period', label: 'RSI' },

  // MACD patterns (handled specially)
  { pattern: /^macd_fast$/i, type: 'macd', paramKey: 'fast', label: 'MACD' },
  { pattern: /^macd_slow$/i, type: 'macd', paramKey: 'slow' },
  { pattern: /^macd_signal$/i, type: 'macd', paramKey: 'signal' },

  // Bollinger Bands patterns
  { pattern: /^bb_period$/i, type: 'bollinger', paramKey: 'period', label: 'Bollinger Bands' },
  { pattern: /^bb_std(_?dev)?$/i, type: 'bollinger', paramKey: 'stdDev' },
  { pattern: /^bollinger_period$/i, type: 'bollinger', paramKey: 'period', label: 'Bollinger Bands' },

  // ATR patterns
  { pattern: /^atr_period$/i, type: 'atr', paramKey: 'period', label: 'ATR' },
  { pattern: /^atr_length$/i, type: 'atr', paramKey: 'period', label: 'ATR' },

  // Stochastic patterns
  { pattern: /^stoch_period$/i, type: 'stochastic', paramKey: 'period', label: 'Stochastic' },
  { pattern: /^stoch_k$/i, type: 'stochastic', paramKey: 'period' },
  { pattern: /^stoch_smooth_k$/i, type: 'stochastic', paramKey: 'smoothK' },
  { pattern: /^stoch_d$/i, type: 'stochastic', paramKey: 'smoothD' },

  // VWMA patterns
  { pattern: /^vwma_period$/i, type: 'vwma', paramKey: 'period', label: 'VWMA' },

  // Parabolic SAR patterns
  { pattern: /^sar_af(_?start)?$/i, type: 'parabolicSar', paramKey: 'afStart', label: 'Parabolic SAR' },
  { pattern: /^sar_af_inc(rement)?$/i, type: 'parabolicSar', paramKey: 'afIncrement' },
  { pattern: /^sar_af_max$/i, type: 'parabolicSar', paramKey: 'afMax' },

  // Supertrend patterns
  { pattern: /^supertrend_period$/i, type: 'supertrend', paramKey: 'period', label: 'Supertrend' },
  { pattern: /^supertrend_mult(iplier)?$/i, type: 'supertrend', paramKey: 'multiplier' },

  // Williams %R patterns
  { pattern: /^williams(_?r)?_period$/i, type: 'williamsR', paramKey: 'period', label: 'Williams %R' },

  // ADX patterns
  { pattern: /^adx_period$/i, type: 'adx', paramKey: 'period', label: 'ADX' },
  { pattern: /^adx_length$/i, type: 'adx', paramKey: 'period', label: 'ADX' },

  // Keltner Channels patterns
  { pattern: /^keltner_period$/i, type: 'keltnerChannels', paramKey: 'period', label: 'Keltner Channels' },
  { pattern: /^keltner_atr(_?period)?$/i, type: 'keltnerChannels', paramKey: 'atrPeriod' },
  { pattern: /^keltner_mult(iplier)?$/i, type: 'keltnerChannels', paramKey: 'multiplier' },

  // Donchian Channels patterns
  { pattern: /^donchian_period$/i, type: 'donchianChannels', paramKey: 'period', label: 'Donchian Channels' },

  // CMF patterns
  { pattern: /^cmf_period$/i, type: 'cmf', paramKey: 'period', label: 'CMF' },

  // MFI patterns
  { pattern: /^mfi_period$/i, type: 'mfi', paramKey: 'period', label: 'MFI' },

  // Ichimoku patterns
  { pattern: /^ichimoku_tenkan$/i, type: 'ichimoku', paramKey: 'tenkanPeriod', label: 'Ichimoku' },
  { pattern: /^ichimoku_kijun$/i, type: 'ichimoku', paramKey: 'kijunPeriod' },
  { pattern: /^ichimoku_senkou(_?b)?$/i, type: 'ichimoku', paramKey: 'senkouBPeriod' },
  { pattern: /^ichimoku_disp(lacement)?$/i, type: 'ichimoku', paramKey: 'displacement' },
];

// Default colors for backtest indicators (slightly different to distinguish)
const BACKTEST_INDICATOR_COLORS: Partial<Record<IndicatorType, string>> = {
  ema: '#FF6B6B', // Coral red
  sma: '#4ECDC4', // Teal
  rsi: '#A78BFA', // Purple
  macd: '#34D399', // Green
  bollinger: '#F59E0B', // Amber
  atr: '#EC4899', // Pink
  stochastic: '#8B5CF6', // Violet
  vwma: '#06B6D4', // Cyan
  parabolicSar: '#F97316', // Orange
  supertrend: '#84CC16', // Lime
  williamsR: '#6366F1', // Indigo
  adx: '#14B8A6', // Teal
  keltnerChannels: '#3B82F6', // Blue
  donchianChannels: '#EAB308', // Yellow
  cmf: '#64748B', // Slate
  mfi: '#DB2777', // Pink
  ichimoku: '#8B5CF6', // Violet
  pivotPoints: '#F59E0B', // Amber
};

// Indicator location mapping
const INDICATOR_LOCATIONS: Record<IndicatorType, 'overlay' | 'panel'> = {
  ema: 'overlay',
  sma: 'overlay',
  rsi: 'panel',
  macd: 'panel',
  bollinger: 'overlay',
  atr: 'panel',
  stochastic: 'panel',
  vwma: 'overlay',
  parabolicSar: 'overlay',
  volume: 'panel',
  supertrend: 'overlay',
  williamsR: 'panel',
  adx: 'panel',
  keltnerChannels: 'overlay',
  donchianChannels: 'overlay',
  vwap: 'overlay',
  obv: 'panel',
  cmf: 'panel',
  mfi: 'panel',
  ichimoku: 'overlay',
  pivotPoints: 'overlay',
  probMinimo: 'panel',
  probMaximo: 'panel',
};

interface ExtractedIndicator {
  type: IndicatorType;
  params: Record<string, number | string>;
  label?: string;
}

/**
 * Extracts indicator configurations from strategy parameters
 */
export function extractIndicatorsFromParams(
  params: Record<string, number | string | boolean>
): IndicatorConfig[] {
  const extractedMap = new Map<string, ExtractedIndicator>();

  // Process each parameter
  for (const [paramName, paramValue] of Object.entries(params)) {
    if (typeof paramValue === 'boolean') continue; // Skip boolean params

    // Find matching pattern
    for (const mapping of PARAM_PATTERNS) {
      if (mapping.pattern.test(paramName)) {
        // Create unique key for this indicator instance
        // For indicators with multiple params (like MACD), group them together
        const indicatorKey = mapping.label
          ? `${mapping.type}-${mapping.label}`
          : mapping.type;

        const existing = extractedMap.get(indicatorKey);
        if (existing) {
          // Add/update parameter
          existing.params[mapping.paramKey] = paramValue;
        } else {
          // Create new indicator
          extractedMap.set(indicatorKey, {
            type: mapping.type,
            params: { [mapping.paramKey]: paramValue },
            label: mapping.label,
          });
        }
        break; // Found a match, stop checking patterns
      }
    }
  }

  // Convert to IndicatorConfig array
  const configs: IndicatorConfig[] = [];
  let idCounter = 0;

  for (const [, indicator] of extractedMap.entries()) {
    configs.push({
      id: `backtest-${indicator.type}-${idCounter++}`,
      type: indicator.type,
      params: indicator.params,
      visible: true,
      color: BACKTEST_INDICATOR_COLORS[indicator.type] || '#888888',
      location: INDICATOR_LOCATIONS[indicator.type] || 'overlay',
      fromBacktest: true,
      backtestLabel: indicator.label,
    });
  }

  return configs;
}

/**
 * Creates a user-friendly label for a backtest indicator
 */
export function getBacktestIndicatorLabel(config: IndicatorConfig): string {
  if (config.backtestLabel) {
    return `${config.backtestLabel} (Estrategia)`;
  }

  const typeLabels: Record<IndicatorType, string> = {
    ema: 'EMA',
    sma: 'SMA',
    rsi: 'RSI',
    macd: 'MACD',
    bollinger: 'Bollinger',
    atr: 'ATR',
    stochastic: 'Stochastic',
    vwma: 'VWMA',
    parabolicSar: 'Parabolic SAR',
    supertrend: 'Supertrend',
    williamsR: 'Williams %R',
    adx: 'ADX',
    keltnerChannels: 'Keltner',
    donchianChannels: 'Donchian',
    volume: 'Volume',
    vwap: 'VWAP',
    obv: 'OBV',
    cmf: 'CMF',
    mfi: 'MFI',
    ichimoku: 'Ichimoku',
    pivotPoints: 'Pivot Points',
    probMinimo: 'Prob. Min (ML)',
    probMaximo: 'Prob. Max (ML)',
  };

  return `${typeLabels[config.type] || config.type} (Estrategia)`;
}
