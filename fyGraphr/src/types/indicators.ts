import type { Time } from 'lightweight-charts';

export type IndicatorType =
  // Existentes
  | 'ema'
  | 'sma'
  | 'rsi'
  | 'macd'
  | 'bollinger'
  | 'atr'
  | 'stochastic'
  // Nuevos - Trend
  | 'vwma'
  | 'parabolicSar'
  | 'supertrend'
  // Nuevos - Momentum
  | 'williamsR'
  | 'adx'
  // Nuevos - Volatility
  | 'keltnerChannels'
  | 'donchianChannels'
  // Nuevos - Volume
  | 'volume'
  | 'vwap'
  | 'obv'
  | 'cmf'
  | 'mfi'
  // Nuevos - Complex
  | 'ichimoku'
  | 'pivotPoints'
  // ML-based
  | 'probMinimo'
  | 'probMaximo';

export type IndicatorLocation = 'overlay' | 'panel';

export interface IndicatorConfig {
  id: string;
  type: IndicatorType;
  params: Record<string, number | string>;
  visible: boolean;
  color?: string;
  location: IndicatorLocation;
  fromBacktest?: boolean; // Flag para indicadores de estrategia
  backtestLabel?: string; // Label personalizado (ej: "EMA Rapida")
}

export interface EMAParams {
  period: number;
}

export interface SMAParams {
  period: number;
}

export interface RSIParams {
  period: number;
  overbought: number;
  oversold: number;
  sellThreshold?: number;
}

export interface MACDParams {
  fast: number;
  slow: number;
  signal: number;
}

export interface BollingerParams {
  period: number;
  stdDev: number;
}

export interface ATRParams {
  period: number;
}

export interface StochasticParams {
  period: number;
  smoothK: number;
  smoothD: number;
}

// Nuevos - Trend
export interface VWMAParams {
  period: number;
}

export interface ParabolicSARParams {
  afStart: number;
  afIncrement: number;
  afMax: number;
}

export interface SupertrendParams {
  period: number;
  multiplier: number;
}

// Nuevos - Momentum
export interface WilliamsRParams {
  period: number;
}

export interface ADXParams {
  period: number;
}

// Nuevos - Volatility
export interface KeltnerChannelsParams {
  period: number;
  atrPeriod: number;
  multiplier: number;
}

export interface DonchianChannelsParams {
  period: number;
}

// Nuevos - Volume
export interface VWAPParams {
  anchor?: string;
}

export interface OBVParams {
  // Sin parametros adicionales
}

export interface CMFParams {
  period: number;
}

export interface MFIParams {
  period: number;
}

// Nuevos - Complex
export interface IchimokuParams {
  tenkanPeriod: number;
  kijunPeriod: number;
  senkouBPeriod: number;
  displacement: number;
}

export interface PivotPointsParams {
  method: 'classic' | 'fibonacci' | 'woodie' | 'camarilla';
}

// ML-based indicators
export interface ProbMinimoParams {
  // No parameters - calculated via API
}

export interface ProbMaximoParams {
  // No parameters - calculated via API
}

export interface IndicatorResult {
  time: Time;
  value: number;
}

export interface MACDResult {
  time: Time;
  macd: number;
  signal: number;
  histogram: number;
}

export interface BollingerResult {
  time: Time;
  upper: number;
  middle: number;
  lower: number;
}

export interface StochasticResult {
  time: Time;
  k: number;
  d: number;
}

// Nuevos - Result interfaces
export interface ParabolicSARResult {
  time: Time;
  sar: number;
  trend: number; // 1 = bullish, -1 = bearish
}

export interface SupertrendResult {
  time: Time;
  supertrend: number;
  direction: number; // 1 = bullish, -1 = bearish
}

export interface ADXResult {
  time: Time;
  adx: number;
  plusDi: number;
  minusDi: number;
}

export interface KeltnerChannelsResult {
  time: Time;
  upper: number;
  middle: number;
  lower: number;
}

export interface DonchianChannelsResult {
  time: Time;
  upper: number;
  middle: number;
  lower: number;
}

export interface IchimokuResult {
  time: Time;
  tenkanSen: number;
  kijunSen: number;
  senkouSpanA: number;
  senkouSpanB: number;
  chikouSpan: number;
}

export interface PivotPointsResult {
  time: Time;
  pivot: number;
  r1: number;
  r2: number;
  r3: number;
  s1: number;
  s2: number;
  s3: number;
}

export interface VolumeResult {
  time: Time;
  value: number;
  color?: string;
}

export const DEFAULT_INDICATOR_COLORS: Record<IndicatorType, string> = {
  // Existentes
  ema: '#2196F3',
  sma: '#FF9800',
  rsi: '#9C27B0',
  macd: '#4CAF50',
  bollinger: '#607D8B',
  atr: '#795548',
  stochastic: '#E91E63',
  // Nuevos - Trend
  vwma: '#00BCD4',
  parabolicSar: '#FF5722',
  supertrend: '#8BC34A',
  // Nuevos - Momentum
  williamsR: '#673AB7',
  adx: '#009688',
  // Nuevos - Volatility
  keltnerChannels: '#3F51B5',
  donchianChannels: '#CDDC39',
  // Nuevos - Volume
  volume: '#26A69A',
  vwap: '#FFC107',
  obv: '#795548',
  cmf: '#607D8B',
  mfi: '#E91E63',
  // Nuevos - Complex
  ichimoku: '#9C27B0',
  pivotPoints: '#FF9800',
  // ML-based
  probMinimo: '#4CAF50',  // Green - indicates buy opportunity
  probMaximo: '#F44336',  // Red - indicates sell opportunity
};

export const INDICATOR_DEFAULTS: Record<IndicatorType, Record<string, number | string>> = {
  // Existentes
  ema: { period: 21 },
  sma: { period: 20 },
  rsi: { period: 14, overbought: 70, oversold: 30, sellThreshold: 80 },
  macd: { fast: 12, slow: 26, signal: 9 },
  bollinger: { period: 20, stdDev: 2 },
  atr: { period: 14 },
  stochastic: { period: 14, smoothK: 3, smoothD: 3 },
  // Nuevos - Trend
  vwma: { period: 20 },
  parabolicSar: { afStart: 0.02, afIncrement: 0.02, afMax: 0.2 },
  supertrend: { period: 10, multiplier: 3 },
  // Nuevos - Momentum
  williamsR: { period: 14 },
  adx: { period: 14 },
  // Nuevos - Volatility
  keltnerChannels: { period: 20, atrPeriod: 10, multiplier: 2 },
  donchianChannels: { period: 20 },
  // Nuevos - Volume
  volume: {},
  vwap: {},
  obv: {},
  cmf: { period: 20 },
  mfi: { period: 14 },
  // Nuevos - Complex
  ichimoku: { tenkanPeriod: 9, kijunPeriod: 26, senkouBPeriod: 52, displacement: 26 },
  pivotPoints: { method: 'classic' },
  // ML-based (with threshold for signal detection)
  probMinimo: { threshold: 80 },  // Signal when prob > 80%
  probMaximo: { threshold: 75 },  // Signal when prob > 75%
};

// Registro de indicadores para la UI
export interface IndicatorMetadata {
  type: IndicatorType;
  name: string;
  shortName: string;
  location: IndicatorLocation;
  description: string;
  requiresVolume: boolean;
}

const INDICATOR_REGISTRY_UNSORTED: IndicatorMetadata[] = [
  // Trend - Overlay
  { type: 'ema', name: 'Exponential Moving Average', shortName: 'EMA', location: 'overlay', description: 'Media movil exponencial', requiresVolume: false },
  { type: 'sma', name: 'Simple Moving Average', shortName: 'SMA', location: 'overlay', description: 'Media movil simple', requiresVolume: false },
  { type: 'vwma', name: 'Volume Weighted MA', shortName: 'VWMA', location: 'overlay', description: 'Media movil ponderada por volumen', requiresVolume: true },
  { type: 'parabolicSar', name: 'Parabolic SAR', shortName: 'PSAR', location: 'overlay', description: 'Stop and Reverse parabolico', requiresVolume: false },
  { type: 'supertrend', name: 'Supertrend', shortName: 'ST', location: 'overlay', description: 'Indicador de tendencia con ATR', requiresVolume: false },
  // Momentum - Panel
  { type: 'rsi', name: 'Relative Strength Index', shortName: 'RSI', location: 'panel', description: 'Indice de fuerza relativa', requiresVolume: false },
  { type: 'macd', name: 'MACD', shortName: 'MACD', location: 'panel', description: 'Convergencia/divergencia de medias', requiresVolume: false },
  { type: 'stochastic', name: 'Stochastic', shortName: 'STOCH', location: 'panel', description: 'Oscilador estocastico', requiresVolume: false },
  { type: 'williamsR', name: 'Williams %R', shortName: 'W%R', location: 'panel', description: 'Oscilador de Williams', requiresVolume: false },
  { type: 'adx', name: 'Average Directional Index', shortName: 'ADX', location: 'panel', description: 'Fuerza de tendencia', requiresVolume: false },
  // Volatility
  { type: 'bollinger', name: 'Bollinger Bands', shortName: 'BB', location: 'overlay', description: 'Bandas de Bollinger', requiresVolume: false },
  { type: 'atr', name: 'Average True Range', shortName: 'ATR', location: 'panel', description: 'Rango verdadero promedio', requiresVolume: false },
  { type: 'keltnerChannels', name: 'Keltner Channels', shortName: 'KC', location: 'overlay', description: 'Canales de Keltner', requiresVolume: false },
  { type: 'donchianChannels', name: 'Donchian Channels', shortName: 'DC', location: 'overlay', description: 'Canales de Donchian', requiresVolume: false },
  // Volume
  { type: 'volume', name: 'Volume', shortName: 'VOL', location: 'panel', description: 'Volumen de transacciones', requiresVolume: true },
  { type: 'vwap', name: 'VWAP', shortName: 'VWAP', location: 'overlay', description: 'Precio promedio ponderado por volumen', requiresVolume: true },
  { type: 'obv', name: 'On-Balance Volume', shortName: 'OBV', location: 'panel', description: 'Volumen en balance', requiresVolume: true },
  { type: 'cmf', name: 'Chaikin Money Flow', shortName: 'CMF', location: 'panel', description: 'Flujo de dinero Chaikin', requiresVolume: true },
  { type: 'mfi', name: 'Money Flow Index', shortName: 'MFI', location: 'panel', description: 'Indice de flujo de dinero', requiresVolume: true },
  // Complex
  { type: 'ichimoku', name: 'Ichimoku Cloud', shortName: 'ICHI', location: 'overlay', description: 'Nube de Ichimoku', requiresVolume: false },
  { type: 'pivotPoints', name: 'Pivot Points', shortName: 'PP', location: 'overlay', description: 'Puntos pivot', requiresVolume: false },
  // ML-based - Panel oscillators (0-100% with thresholds)
  { type: 'probMinimo', name: 'Prob. Local Minimum (ML)', shortName: 'PMin', location: 'panel', description: 'Probabilidad ML de minimo local (senal de compra)', requiresVolume: true },
  { type: 'probMaximo', name: 'Prob. Local Maximum (ML)', shortName: 'PMax', location: 'panel', description: 'Probabilidad ML de maximo local (senal de venta)', requiresVolume: true },
];

// Ordenado alfabeticamente por nombre
export const INDICATOR_REGISTRY: IndicatorMetadata[] = INDICATOR_REGISTRY_UNSORTED.sort((a, b) => a.name.localeCompare(b.name));
