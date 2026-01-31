import type { Time } from 'lightweight-charts';

export interface OHLCVData {
  timestamp: string | number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number;
  signal?: -1 | 0 | 1;
}

export interface CandleData {
  time: Time;
  open: number;
  high: number;
  low: number;
  close: number;
}

export interface VolumeData {
  time: Time;
  value: number;
  color: string;
}

export interface TimeSeriesData {
  time: Time;
  value: number;
}

export type Timeframe = '1m' | '5m' | '15m' | '30m' | '1h' | '2h' | '4h' | '1d' | '1w' | '1M';

export interface DataRange {
  from: Time;
  to: Time;
}
