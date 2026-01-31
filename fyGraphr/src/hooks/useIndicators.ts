import { useMemo } from 'react';
import type {
  OHLCVData,
  IndicatorConfig,
  IndicatorResult,
  MACDResult,
  BollingerResult,
  StochasticResult,
  ParabolicSARResult,
  SupertrendResult,
  ADXResult,
  KeltnerChannelsResult,
  DonchianChannelsResult,
  IchimokuResult,
  PivotPointsResult,
  VolumeResult,
  IndicatorType,
} from '../types';
import {
  calculateEMA,
  calculateSMA,
  calculateRSI,
  calculateMACD,
  calculateBollingerBands,
  calculateATR,
  calculateStochastic,
  calculateVWMA,
  calculateParabolicSAR,
  calculateSupertrend,
  calculateWilliamsR,
  calculateADX,
  calculateKeltnerChannels,
  calculateDonchianChannels,
  calculateVolume,
  calculateVWAP,
  calculateOBV,
  calculateCMF,
  calculateMFI,
  calculateIchimoku,
  calculatePivotPoints,
} from '../services/indicatorCalculator';

type IndicatorResultUnion =
  | IndicatorResult[]
  | MACDResult[]
  | BollingerResult[]
  | StochasticResult[]
  | ParabolicSARResult[]
  | SupertrendResult[]
  | ADXResult[]
  | KeltnerChannelsResult[]
  | DonchianChannelsResult[]
  | IchimokuResult[]
  | PivotPointsResult[]
  | VolumeResult[];

export interface IndicatorData {
  id: string;
  type: string;
  data: IndicatorResultUnion;
  color: string;
  fromBacktest?: boolean;
  backtestLabel?: string;
}

export function useIndicators(
  data: OHLCVData[],
  indicators: IndicatorConfig[]
): IndicatorData[] {
  return useMemo(() => {
    if (!data.length) return [];

    return indicators
      .filter((ind) => ind.visible)
      .map((ind) => {
        let result: IndicatorResultUnion = [];

        try {
          const p = ind.params;
          switch (ind.type) {
            // Existentes
            case 'ema':
              result = calculateEMA(data, (p.period as number) || 21);
              break;
            case 'sma':
              result = calculateSMA(data, (p.period as number) || 20);
              break;
            case 'rsi':
              result = calculateRSI(data, (p.period as number) || 14);
              break;
            case 'macd':
              result = calculateMACD(
                data,
                (p.fast as number) || 12,
                (p.slow as number) || 26,
                (p.signal as number) || 9
              );
              break;
            case 'bollinger':
              result = calculateBollingerBands(
                data,
                (p.period as number) || 20,
                (p.stdDev as number) || 2
              );
              break;
            case 'atr':
              result = calculateATR(data, (p.period as number) || 14);
              break;
            case 'stochastic':
              result = calculateStochastic(
                data,
                (p.period as number) || 14,
                (p.smoothK as number) || 3,
                (p.smoothD as number) || 3
              );
              break;
            // Nuevos - Trend
            case 'vwma':
              result = calculateVWMA(data, (p.period as number) || 20);
              break;
            case 'parabolicSar':
              result = calculateParabolicSAR(
                data,
                (p.afStart as number) || 0.02,
                (p.afIncrement as number) || 0.02,
                (p.afMax as number) || 0.2
              );
              break;
            case 'supertrend':
              result = calculateSupertrend(
                data,
                (p.period as number) || 10,
                (p.multiplier as number) || 3
              );
              break;
            // Nuevos - Momentum
            case 'williamsR':
              result = calculateWilliamsR(data, (p.period as number) || 14);
              break;
            case 'adx':
              result = calculateADX(data, (p.period as number) || 14);
              break;
            // Nuevos - Volatility
            case 'keltnerChannels':
              result = calculateKeltnerChannels(
                data,
                (p.period as number) || 20,
                (p.atrPeriod as number) || 10,
                (p.multiplier as number) || 2
              );
              break;
            case 'donchianChannels':
              result = calculateDonchianChannels(data, (p.period as number) || 20);
              break;
            // Nuevos - Volume
            case 'volume':
              result = calculateVolume(data);
              break;
            case 'vwap':
              result = calculateVWAP(data);
              break;
            case 'obv':
              result = calculateOBV(data);
              break;
            case 'cmf':
              result = calculateCMF(data, (p.period as number) || 20);
              break;
            case 'mfi':
              result = calculateMFI(data, (p.period as number) || 14);
              break;
            // Nuevos - Complex
            case 'ichimoku':
              result = calculateIchimoku(
                data,
                (p.tenkanPeriod as number) || 9,
                (p.kijunPeriod as number) || 26,
                (p.senkouBPeriod as number) || 52,
                (p.displacement as number) || 26
              );
              break;
            case 'pivotPoints':
              result = calculatePivotPoints(data, (p.method as string) || 'classic');
              break;
          }
        } catch (e) {
          console.error(`Error calculating ${ind.type}:`, e);
        }

        return {
          id: ind.id,
          type: ind.type,
          data: result,
          color: ind.color || '#2196F3',
          fromBacktest: ind.fromBacktest,
          backtestLabel: ind.backtestLabel,
        };
      });
  }, [data, indicators]);
}

// Tipos de indicadores overlay (se dibujan sobre el grafico de velas)
const OVERLAY_TYPES: IndicatorType[] = [
  'ema',
  'sma',
  'bollinger',
  'vwma',
  'parabolicSar',
  'supertrend',
  'keltnerChannels',
  'donchianChannels',
  'vwap',
  'ichimoku',
  'pivotPoints',
];

// Tipos de indicadores de panel (se dibujan en paneles separados debajo)
const PANEL_TYPES: IndicatorType[] = [
  'rsi',
  'macd',
  'atr',
  'stochastic',
  'williamsR',
  'adx',
  'volume',
  'obv',
  'cmf',
  'mfi',
  'probMinimo',
  'probMaximo',
];

// Hook especifico para overlays
export function useOverlayIndicators(
  data: OHLCVData[],
  indicators: IndicatorConfig[]
) {
  const allIndicators = useIndicators(data, indicators);
  return allIndicators.filter((ind) =>
    OVERLAY_TYPES.includes(ind.type as IndicatorType)
  );
}

// Hook especifico para paneles
export function usePanelIndicators(
  data: OHLCVData[],
  indicators: IndicatorConfig[]
) {
  const allIndicators = useIndicators(data, indicators);
  return allIndicators.filter((ind) =>
    PANEL_TYPES.includes(ind.type as IndicatorType)
  );
}
