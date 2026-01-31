import type { Time } from 'lightweight-charts';
import type {
  OHLCVData,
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
} from '../types';

// Simple Moving Average
export function calculateSMA(
  data: OHLCVData[],
  period: number
): IndicatorResult[] {
  const results: IndicatorResult[] = [];

  for (let i = period - 1; i < data.length; i++) {
    let sum = 0;
    for (let j = 0; j < period; j++) {
      sum += data[i - j].close;
    }
    results.push({
      time: data[i].timestamp as Time,
      value: sum / period,
    });
  }

  return results;
}

// Exponential Moving Average
export function calculateEMA(
  data: OHLCVData[],
  period: number
): IndicatorResult[] {
  if (data.length < period) return [];

  const results: IndicatorResult[] = [];
  const multiplier = 2 / (period + 1);

  // Primera EMA es SMA
  let sum = 0;
  for (let i = 0; i < period; i++) {
    sum += data[i].close;
  }
  let prevEMA = sum / period;
  results.push({
    time: data[period - 1].timestamp as Time,
    value: prevEMA,
  });

  // Calcular resto de EMAs
  for (let i = period; i < data.length; i++) {
    const ema = (data[i].close - prevEMA) * multiplier + prevEMA;
    results.push({
      time: data[i].timestamp as Time,
      value: ema,
    });
    prevEMA = ema;
  }

  return results;
}

// Relative Strength Index
export function calculateRSI(
  data: OHLCVData[],
  period: number = 14
): IndicatorResult[] {
  if (data.length < period + 1) return [];

  const results: IndicatorResult[] = [];
  const gains: number[] = [];
  const losses: number[] = [];

  // Calcular cambios
  for (let i = 1; i < data.length; i++) {
    const change = data[i].close - data[i - 1].close;
    gains.push(change > 0 ? change : 0);
    losses.push(change < 0 ? -change : 0);
  }

  // Primera media (SMA)
  let avgGain = gains.slice(0, period).reduce((a, b) => a + b, 0) / period;
  let avgLoss = losses.slice(0, period).reduce((a, b) => a + b, 0) / period;

  // Primer RSI
  const rs = avgLoss === 0 ? 100 : avgGain / avgLoss;
  const rsi = 100 - 100 / (1 + rs);
  results.push({
    time: data[period].timestamp as Time,
    value: rsi,
  });

  // RSI con smoothing
  for (let i = period; i < gains.length; i++) {
    avgGain = (avgGain * (period - 1) + gains[i]) / period;
    avgLoss = (avgLoss * (period - 1) + losses[i]) / period;

    const rs = avgLoss === 0 ? 100 : avgGain / avgLoss;
    const rsi = 100 - 100 / (1 + rs);

    results.push({
      time: data[i + 1].timestamp as Time,
      value: rsi,
    });
  }

  return results;
}

// MACD
export function calculateMACD(
  data: OHLCVData[],
  fastPeriod: number = 12,
  slowPeriod: number = 26,
  signalPeriod: number = 9
): MACDResult[] {
  if (data.length < slowPeriod) return [];

  const fastEMA = calculateEMA(data, fastPeriod);
  const slowEMA = calculateEMA(data, slowPeriod);

  // Crear map de EMA rápida por tiempo
  const fastEMAMap = new Map<string, number>();
  fastEMA.forEach((e) => fastEMAMap.set(String(e.time), e.value));

  // Calcular línea MACD
  const macdLine: { time: Time; value: number }[] = [];
  for (const slow of slowEMA) {
    const fast = fastEMAMap.get(String(slow.time));
    if (fast !== undefined) {
      macdLine.push({
        time: slow.time,
        value: fast - slow.value,
      });
    }
  }

  if (macdLine.length < signalPeriod) return [];

  // Calcular línea de señal (EMA del MACD)
  const macdData: OHLCVData[] = macdLine.map((m) => ({
    timestamp: m.time as number,
    open: m.value,
    high: m.value,
    low: m.value,
    close: m.value,
  }));

  const signalLine = calculateEMA(macdData, signalPeriod);
  const signalMap = new Map<string, number>();
  signalLine.forEach((s) => signalMap.set(String(s.time), s.value));

  // Combinar resultados
  const results: MACDResult[] = [];
  for (const m of macdLine) {
    const signal = signalMap.get(String(m.time));
    if (signal !== undefined) {
      results.push({
        time: m.time,
        macd: m.value,
        signal: signal,
        histogram: m.value - signal,
      });
    }
  }

  return results;
}

// Bollinger Bands
export function calculateBollingerBands(
  data: OHLCVData[],
  period: number = 20,
  stdDev: number = 2
): BollingerResult[] {
  if (data.length < period) return [];

  const results: BollingerResult[] = [];
  const sma = calculateSMA(data, period);
  const smaMap = new Map<string, number>();
  sma.forEach((s) => smaMap.set(String(s.time), s.value));

  for (let i = period - 1; i < data.length; i++) {
    const middle = smaMap.get(String(data[i].timestamp));
    if (middle === undefined) continue;

    // Calcular desviación estándar
    let sumSq = 0;
    for (let j = 0; j < period; j++) {
      const diff = data[i - j].close - middle;
      sumSq += diff * diff;
    }
    const std = Math.sqrt(sumSq / period);

    results.push({
      time: data[i].timestamp as Time,
      upper: middle + stdDev * std,
      middle: middle,
      lower: middle - stdDev * std,
    });
  }

  return results;
}

// ATR (Average True Range)
export function calculateATR(
  data: OHLCVData[],
  period: number = 14
): IndicatorResult[] {
  if (data.length < period + 1) return [];

  const results: IndicatorResult[] = [];
  const trueRanges: number[] = [];

  // Calcular True Range
  for (let i = 1; i < data.length; i++) {
    const high = data[i].high;
    const low = data[i].low;
    const prevClose = data[i - 1].close;

    const tr = Math.max(
      high - low,
      Math.abs(high - prevClose),
      Math.abs(low - prevClose)
    );
    trueRanges.push(tr);
  }

  // Primera ATR (SMA)
  let atr = trueRanges.slice(0, period).reduce((a, b) => a + b, 0) / period;
  results.push({
    time: data[period].timestamp as Time,
    value: atr,
  });

  // ATR con smoothing
  for (let i = period; i < trueRanges.length; i++) {
    atr = (atr * (period - 1) + trueRanges[i]) / period;
    results.push({
      time: data[i + 1].timestamp as Time,
      value: atr,
    });
  }

  return results;
}

// Stochastic Oscillator
export function calculateStochastic(
  data: OHLCVData[],
  period: number = 14,
  smoothK: number = 3,
  smoothD: number = 3
): StochasticResult[] {
  if (data.length < period) return [];

  const rawK: { time: Time; value: number }[] = [];

  // Calcular %K raw
  for (let i = period - 1; i < data.length; i++) {
    let highestHigh = -Infinity;
    let lowestLow = Infinity;

    for (let j = 0; j < period; j++) {
      highestHigh = Math.max(highestHigh, data[i - j].high);
      lowestLow = Math.min(lowestLow, data[i - j].low);
    }

    const range = highestHigh - lowestLow;
    const k = range === 0 ? 50 : ((data[i].close - lowestLow) / range) * 100;

    rawK.push({
      time: data[i].timestamp as Time,
      value: k,
    });
  }

  // Suavizar %K
  const smoothedK: { time: Time; value: number }[] = [];
  for (let i = smoothK - 1; i < rawK.length; i++) {
    let sum = 0;
    for (let j = 0; j < smoothK; j++) {
      sum += rawK[i - j].value;
    }
    smoothedK.push({
      time: rawK[i].time,
      value: sum / smoothK,
    });
  }

  // Calcular %D (SMA de %K suavizado)
  const results: StochasticResult[] = [];
  for (let i = smoothD - 1; i < smoothedK.length; i++) {
    let sum = 0;
    for (let j = 0; j < smoothD; j++) {
      sum += smoothedK[i - j].value;
    }
    results.push({
      time: smoothedK[i].time,
      k: smoothedK[i].value,
      d: sum / smoothD,
    });
  }

  return results;
}

// ============ NUEVOS INDICADORES ============

// Volume Weighted Moving Average (VWMA)
export function calculateVWMA(
  data: OHLCVData[],
  period: number
): IndicatorResult[] {
  if (data.length < period) return [];

  const results: IndicatorResult[] = [];

  for (let i = period - 1; i < data.length; i++) {
    let sumPV = 0;
    let sumV = 0;
    for (let j = 0; j < period; j++) {
      const d = data[i - j];
      sumPV += d.close * (d.volume || 0);
      sumV += d.volume || 0;
    }
    results.push({
      time: data[i].timestamp as Time,
      value: sumV > 0 ? sumPV / sumV : data[i].close,
    });
  }

  return results;
}

// Parabolic SAR
export function calculateParabolicSAR(
  data: OHLCVData[],
  afStart: number = 0.02,
  afIncrement: number = 0.02,
  afMax: number = 0.2
): ParabolicSARResult[] {
  if (data.length < 2) return [];

  const n = data.length;
  const sar: number[] = new Array(n).fill(0);
  const trend: number[] = new Array(n).fill(0);
  const ep: number[] = new Array(n).fill(0);
  const af: number[] = new Array(n).fill(0);

  // Initialize
  trend[0] = data[1].close > data[0].close ? 1 : -1;

  if (trend[0] === 1) {
    sar[0] = data[0].low;
    ep[0] = data[0].high;
  } else {
    sar[0] = data[0].high;
    ep[0] = data[0].low;
  }
  af[0] = afStart;

  for (let i = 1; i < n; i++) {
    // Calculate new SAR
    sar[i] = sar[i - 1] + af[i - 1] * (ep[i - 1] - sar[i - 1]);

    if (trend[i - 1] === 1) {
      // Uptrend
      sar[i] = Math.min(sar[i], data[i - 1].low);
      if (i >= 2) {
        sar[i] = Math.min(sar[i], data[i - 2].low);
      }

      // Check for trend reversal
      if (data[i].low < sar[i]) {
        trend[i] = -1;
        sar[i] = ep[i - 1];
        ep[i] = data[i].low;
        af[i] = afStart;
      } else {
        trend[i] = 1;
        if (data[i].high > ep[i - 1]) {
          ep[i] = data[i].high;
          af[i] = Math.min(af[i - 1] + afIncrement, afMax);
        } else {
          ep[i] = ep[i - 1];
          af[i] = af[i - 1];
        }
      }
    } else {
      // Downtrend
      sar[i] = Math.max(sar[i], data[i - 1].high);
      if (i >= 2) {
        sar[i] = Math.max(sar[i], data[i - 2].high);
      }

      // Check for trend reversal
      if (data[i].high > sar[i]) {
        trend[i] = 1;
        sar[i] = ep[i - 1];
        ep[i] = data[i].high;
        af[i] = afStart;
      } else {
        trend[i] = -1;
        if (data[i].low < ep[i - 1]) {
          ep[i] = data[i].low;
          af[i] = Math.min(af[i - 1] + afIncrement, afMax);
        } else {
          ep[i] = ep[i - 1];
          af[i] = af[i - 1];
        }
      }
    }
  }

  return data.map((d, i) => ({
    time: d.timestamp as Time,
    sar: sar[i],
    trend: trend[i],
  }));
}

// Supertrend
export function calculateSupertrend(
  data: OHLCVData[],
  period: number = 10,
  multiplier: number = 3
): SupertrendResult[] {
  if (data.length < period + 1) return [];

  const n = data.length;
  const atr = calculateATR(data, period);
  const atrMap = new Map<string, number>();
  atr.forEach((a) => atrMap.set(String(a.time), a.value));

  const supertrend: number[] = new Array(n).fill(0);
  const direction: number[] = new Array(n).fill(1);
  const finalUpper: number[] = new Array(n).fill(0);
  const finalLower: number[] = new Array(n).fill(0);

  const firstValid = period;

  for (let i = 0; i < n; i++) {
    const atrVal = atrMap.get(String(data[i].timestamp)) || 0;
    const hl2 = (data[i].high + data[i].low) / 2;
    const upperBand = hl2 + multiplier * atrVal;
    const lowerBand = hl2 - multiplier * atrVal;

    if (i < firstValid) {
      finalUpper[i] = upperBand;
      finalLower[i] = lowerBand;
      continue;
    }

    // Update final upper band
    if (upperBand < finalUpper[i - 1] || data[i - 1].close > finalUpper[i - 1]) {
      finalUpper[i] = upperBand;
    } else {
      finalUpper[i] = finalUpper[i - 1];
    }

    // Update final lower band
    if (lowerBand > finalLower[i - 1] || data[i - 1].close < finalLower[i - 1]) {
      finalLower[i] = lowerBand;
    } else {
      finalLower[i] = finalLower[i - 1];
    }
  }

  // Calculate supertrend and direction
  for (let i = firstValid; i < n; i++) {
    if (direction[i - 1] === 1) {
      if (data[i].close < finalLower[i]) {
        direction[i] = -1;
        supertrend[i] = finalUpper[i];
      } else {
        direction[i] = 1;
        supertrend[i] = finalLower[i];
      }
    } else {
      if (data[i].close > finalUpper[i]) {
        direction[i] = 1;
        supertrend[i] = finalLower[i];
      } else {
        direction[i] = -1;
        supertrend[i] = finalUpper[i];
      }
    }
  }

  const results: SupertrendResult[] = [];
  for (let i = firstValid; i < n; i++) {
    results.push({
      time: data[i].timestamp as Time,
      supertrend: supertrend[i],
      direction: direction[i],
    });
  }

  return results;
}

// Williams %R
export function calculateWilliamsR(
  data: OHLCVData[],
  period: number = 14
): IndicatorResult[] {
  if (data.length < period) return [];

  const results: IndicatorResult[] = [];

  for (let i = period - 1; i < data.length; i++) {
    let highestHigh = -Infinity;
    let lowestLow = Infinity;

    for (let j = 0; j < period; j++) {
      highestHigh = Math.max(highestHigh, data[i - j].high);
      lowestLow = Math.min(lowestLow, data[i - j].low);
    }

    const range = highestHigh - lowestLow;
    const williamsR = range === 0 ? -50 : (-100 * (highestHigh - data[i].close)) / range;

    results.push({
      time: data[i].timestamp as Time,
      value: williamsR,
    });
  }

  return results;
}

// ADX (Average Directional Index)
export function calculateADX(
  data: OHLCVData[],
  period: number = 14
): ADXResult[] {
  if (data.length < period * 2) return [];

  const n = data.length;
  const tr: number[] = [];
  const plusDM: number[] = [];
  const minusDM: number[] = [];

  // Calculate TR, +DM, -DM
  for (let i = 1; i < n; i++) {
    const high = data[i].high;
    const low = data[i].low;
    const prevHigh = data[i - 1].high;
    const prevLow = data[i - 1].low;
    const prevClose = data[i - 1].close;

    // True Range
    const trVal = Math.max(high - low, Math.abs(high - prevClose), Math.abs(low - prevClose));
    tr.push(trVal);

    // Directional Movement
    const upMove = high - prevHigh;
    const downMove = prevLow - low;

    if (upMove > downMove && upMove > 0) {
      plusDM.push(upMove);
    } else {
      plusDM.push(0);
    }

    if (downMove > upMove && downMove > 0) {
      minusDM.push(downMove);
    } else {
      minusDM.push(0);
    }
  }

  // Wilder's smoothing
  const wilderSmooth = (arr: number[], period: number): number[] => {
    const result: number[] = [];
    let sum = arr.slice(0, period).reduce((a, b) => a + b, 0);
    result.push(sum);

    for (let i = period; i < arr.length; i++) {
      sum = sum - sum / period + arr[i];
      result.push(sum);
    }

    return result;
  };

  const smoothTR = wilderSmooth(tr, period);
  const smoothPlusDM = wilderSmooth(plusDM, period);
  const smoothMinusDM = wilderSmooth(minusDM, period);

  const plusDI: number[] = [];
  const minusDI: number[] = [];
  const dx: number[] = [];

  for (let i = 0; i < smoothTR.length; i++) {
    const pdi = smoothTR[i] > 0 ? (100 * smoothPlusDM[i]) / smoothTR[i] : 0;
    const mdi = smoothTR[i] > 0 ? (100 * smoothMinusDM[i]) / smoothTR[i] : 0;
    plusDI.push(pdi);
    minusDI.push(mdi);

    const diSum = pdi + mdi;
    dx.push(diSum > 0 ? (100 * Math.abs(pdi - mdi)) / diSum : 0);
  }

  // Smooth DX to get ADX
  const smoothDX = wilderSmooth(dx, period);

  const results: ADXResult[] = [];
  const startIndex = period * 2 - 1;

  for (let i = 0; i < smoothDX.length; i++) {
    const dataIndex = startIndex + i;
    if (dataIndex < n) {
      results.push({
        time: data[dataIndex].timestamp as Time,
        adx: smoothDX[i] / period,
        plusDi: plusDI[period - 1 + i],
        minusDi: minusDI[period - 1 + i],
      });
    }
  }

  return results;
}

// Keltner Channels
export function calculateKeltnerChannels(
  data: OHLCVData[],
  period: number = 20,
  atrPeriod: number = 10,
  multiplier: number = 2
): KeltnerChannelsResult[] {
  if (data.length < Math.max(period, atrPeriod)) return [];

  const ema = calculateEMA(data, period);
  const atr = calculateATR(data, atrPeriod);

  const emaMap = new Map<string, number>();
  ema.forEach((e) => emaMap.set(String(e.time), e.value));

  const atrMap = new Map<string, number>();
  atr.forEach((a) => atrMap.set(String(a.time), a.value));

  const results: KeltnerChannelsResult[] = [];

  for (const d of data) {
    const middle = emaMap.get(String(d.timestamp));
    const atrVal = atrMap.get(String(d.timestamp));

    if (middle !== undefined && atrVal !== undefined) {
      results.push({
        time: d.timestamp as Time,
        upper: middle + multiplier * atrVal,
        middle: middle,
        lower: middle - multiplier * atrVal,
      });
    }
  }

  return results;
}

// Donchian Channels
export function calculateDonchianChannels(
  data: OHLCVData[],
  period: number = 20
): DonchianChannelsResult[] {
  if (data.length < period) return [];

  const results: DonchianChannelsResult[] = [];

  for (let i = period - 1; i < data.length; i++) {
    let highestHigh = -Infinity;
    let lowestLow = Infinity;

    for (let j = 0; j < period; j++) {
      highestHigh = Math.max(highestHigh, data[i - j].high);
      lowestLow = Math.min(lowestLow, data[i - j].low);
    }

    results.push({
      time: data[i].timestamp as Time,
      upper: highestHigh,
      middle: (highestHigh + lowestLow) / 2,
      lower: lowestLow,
    });
  }

  return results;
}

// VWAP (Volume Weighted Average Price)
export function calculateVWAP(data: OHLCVData[]): IndicatorResult[] {
  if (data.length === 0) return [];

  const results: IndicatorResult[] = [];
  let cumulativeTPV = 0;
  let cumulativeVolume = 0;

  for (const d of data) {
    const typicalPrice = (d.high + d.low + d.close) / 3;
    const volume = d.volume || 0;

    cumulativeTPV += typicalPrice * volume;
    cumulativeVolume += volume;

    results.push({
      time: d.timestamp as Time,
      value: cumulativeVolume > 0 ? cumulativeTPV / cumulativeVolume : typicalPrice,
    });
  }

  return results;
}

// OBV (On-Balance Volume)
export function calculateOBV(data: OHLCVData[]): IndicatorResult[] {
  if (data.length === 0) return [];

  const results: IndicatorResult[] = [];
  let obv = 0;

  results.push({
    time: data[0].timestamp as Time,
    value: obv,
  });

  for (let i = 1; i < data.length; i++) {
    const volume = data[i].volume || 0;
    if (data[i].close > data[i - 1].close) {
      obv += volume;
    } else if (data[i].close < data[i - 1].close) {
      obv -= volume;
    }

    results.push({
      time: data[i].timestamp as Time,
      value: obv,
    });
  }

  return results;
}

// CMF (Chaikin Money Flow)
export function calculateCMF(
  data: OHLCVData[],
  period: number = 20
): IndicatorResult[] {
  if (data.length < period) return [];

  const results: IndicatorResult[] = [];

  for (let i = period - 1; i < data.length; i++) {
    let sumMFV = 0;
    let sumVolume = 0;

    for (let j = 0; j < period; j++) {
      const d = data[i - j];
      const hlDiff = d.high - d.low;
      const mfm = hlDiff > 0 ? ((d.close - d.low) - (d.high - d.close)) / hlDiff : 0;
      const volume = d.volume || 0;

      sumMFV += mfm * volume;
      sumVolume += volume;
    }

    results.push({
      time: data[i].timestamp as Time,
      value: sumVolume > 0 ? sumMFV / sumVolume : 0,
    });
  }

  return results;
}

// MFI (Money Flow Index)
export function calculateMFI(
  data: OHLCVData[],
  period: number = 14
): IndicatorResult[] {
  if (data.length < period + 1) return [];

  const typicalPrices: number[] = data.map((d) => (d.high + d.low + d.close) / 3);
  const rawMoneyFlow: number[] = data.map((d, i) => typicalPrices[i] * (d.volume || 0));

  const results: IndicatorResult[] = [];

  for (let i = period; i < data.length; i++) {
    let positiveFlow = 0;
    let negativeFlow = 0;

    for (let j = 1; j <= period; j++) {
      const idx = i - period + j;
      if (typicalPrices[idx] > typicalPrices[idx - 1]) {
        positiveFlow += rawMoneyFlow[idx];
      } else if (typicalPrices[idx] < typicalPrices[idx - 1]) {
        negativeFlow += rawMoneyFlow[idx];
      }
    }

    const mfr = negativeFlow > 0 ? positiveFlow / negativeFlow : 100;
    const mfi = 100 - 100 / (1 + mfr);

    results.push({
      time: data[i].timestamp as Time,
      value: mfi,
    });
  }

  return results;
}

// Ichimoku Cloud
export function calculateIchimoku(
  data: OHLCVData[],
  tenkanPeriod: number = 9,
  kijunPeriod: number = 26,
  senkouBPeriod: number = 52,
  _displacement: number = 26
): IchimokuResult[] {
  const maxPeriod = Math.max(tenkanPeriod, kijunPeriod, senkouBPeriod);
  if (data.length < maxPeriod) return [];

  const midpoint = (startIdx: number, period: number): number => {
    let highest = -Infinity;
    let lowest = Infinity;
    for (let i = 0; i < period && startIdx - i >= 0; i++) {
      highest = Math.max(highest, data[startIdx - i].high);
      lowest = Math.min(lowest, data[startIdx - i].low);
    }
    return (highest + lowest) / 2;
  };

  const results: IchimokuResult[] = [];

  for (let i = maxPeriod - 1; i < data.length; i++) {
    const tenkanSen = midpoint(i, tenkanPeriod);
    const kijunSen = midpoint(i, kijunPeriod);
    const senkouSpanA = (tenkanSen + kijunSen) / 2;
    const senkouSpanB = midpoint(i, senkouBPeriod);
    const chikouSpan = data[i].close;

    results.push({
      time: data[i].timestamp as Time,
      tenkanSen,
      kijunSen,
      senkouSpanA,
      senkouSpanB,
      chikouSpan,
    });
  }

  return results;
}

// Pivot Points
export function calculatePivotPoints(
  data: OHLCVData[],
  method: string = 'classic'
): PivotPointsResult[] {
  if (data.length < 2) return [];

  const results: PivotPointsResult[] = [];

  for (let i = 1; i < data.length; i++) {
    const prev = data[i - 1];
    const high = prev.high;
    const low = prev.low;
    const close = prev.close;
    const range = high - low;

    let pivot: number, r1: number, r2: number, r3: number, s1: number, s2: number, s3: number;

    switch (method) {
      case 'fibonacci':
        pivot = (high + low + close) / 3;
        r1 = pivot + 0.382 * range;
        r2 = pivot + 0.618 * range;
        r3 = pivot + 1.0 * range;
        s1 = pivot - 0.382 * range;
        s2 = pivot - 0.618 * range;
        s3 = pivot - 1.0 * range;
        break;

      case 'woodie':
        pivot = (high + low + 2 * close) / 4;
        r1 = 2 * pivot - low;
        r2 = pivot + range;
        r3 = r1 + range;
        s1 = 2 * pivot - high;
        s2 = pivot - range;
        s3 = s1 - range;
        break;

      case 'camarilla':
        pivot = (high + low + close) / 3;
        r1 = close + (range * 1.1) / 12;
        r2 = close + (range * 1.1) / 6;
        r3 = close + (range * 1.1) / 4;
        s1 = close - (range * 1.1) / 12;
        s2 = close - (range * 1.1) / 6;
        s3 = close - (range * 1.1) / 4;
        break;

      case 'classic':
      default:
        pivot = (high + low + close) / 3;
        r1 = 2 * pivot - low;
        r2 = pivot + range;
        r3 = high + 2 * (pivot - low);
        s1 = 2 * pivot - high;
        s2 = pivot - range;
        s3 = low - 2 * (high - pivot);
        break;
    }

    results.push({
      time: data[i].timestamp as Time,
      pivot,
      r1,
      r2,
      r3,
      s1,
      s2,
      s3,
    });
  }

  return results;
}

// Volume (barras de volumen con color según dirección)
export function calculateVolume(data: OHLCVData[]): VolumeResult[] {
  if (data.length === 0) return [];

  return data.map((d) => ({
    time: d.timestamp as Time,
    value: d.volume || 0,
    color: d.close >= d.open ? '#26A69A' : '#EF5350',
  }));
}

// ============ FIN NUEVOS INDICADORES ============

// Tipo union para todos los resultados de indicadores
export type AnyIndicatorResult =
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

// Función utilitaria para calcular cualquier indicador
export function calculateIndicator(
  type: string,
  data: OHLCVData[],
  params: Record<string, number | string>
): AnyIndicatorResult {
  switch (type) {
    // Existentes
    case 'sma':
      return calculateSMA(data, (params.period as number) || 20);
    case 'ema':
      return calculateEMA(data, (params.period as number) || 21);
    case 'rsi':
      return calculateRSI(data, (params.period as number) || 14);
    case 'macd':
      return calculateMACD(data, (params.fast as number) || 12, (params.slow as number) || 26, (params.signal as number) || 9);
    case 'bollinger':
      return calculateBollingerBands(data, (params.period as number) || 20, (params.stdDev as number) || 2);
    case 'atr':
      return calculateATR(data, (params.period as number) || 14);
    case 'stochastic':
      return calculateStochastic(data, (params.period as number) || 14, (params.smoothK as number) || 3, (params.smoothD as number) || 3);
    // Nuevos - Trend
    case 'vwma':
      return calculateVWMA(data, (params.period as number) || 20);
    case 'parabolicSar':
      return calculateParabolicSAR(data, (params.afStart as number) || 0.02, (params.afIncrement as number) || 0.02, (params.afMax as number) || 0.2);
    case 'supertrend':
      return calculateSupertrend(data, (params.period as number) || 10, (params.multiplier as number) || 3);
    // Nuevos - Momentum
    case 'williamsR':
      return calculateWilliamsR(data, (params.period as number) || 14);
    case 'adx':
      return calculateADX(data, (params.period as number) || 14);
    // Nuevos - Volatility
    case 'keltnerChannels':
      return calculateKeltnerChannels(data, (params.period as number) || 20, (params.atrPeriod as number) || 10, (params.multiplier as number) || 2);
    case 'donchianChannels':
      return calculateDonchianChannels(data, (params.period as number) || 20);
    // Nuevos - Volume
    case 'volume':
      return calculateVolume(data);
    case 'vwap':
      return calculateVWAP(data);
    case 'obv':
      return calculateOBV(data);
    case 'cmf':
      return calculateCMF(data, (params.period as number) || 20);
    case 'mfi':
      return calculateMFI(data, (params.period as number) || 14);
    // Nuevos - Complex
    case 'ichimoku':
      return calculateIchimoku(
        data,
        (params.tenkanPeriod as number) || 9,
        (params.kijunPeriod as number) || 26,
        (params.senkouBPeriod as number) || 52,
        (params.displacement as number) || 26
      );
    case 'pivotPoints':
      return calculatePivotPoints(data, (params.method as string) || 'classic');
    default:
      throw new Error(`Unknown indicator type: ${type}`);
  }
}
