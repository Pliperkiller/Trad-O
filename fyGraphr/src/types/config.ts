import type { Time } from 'lightweight-charts';
import type { IndicatorConfig } from './indicators';
import type { Annotations } from './annotations';
import type { Timeframe } from './ohlcv';

export type Theme = 'dark' | 'light';

export interface ChartConfig {
  version: string;
  symbol: string;
  timeframe: Timeframe;
  theme: Theme;
  indicators: IndicatorConfig[];
  annotations: Annotations;
  visibleRange?: {
    from: Time;
    to: Time;
  };
}

export interface ChartOptions {
  priceScale: {
    autoScale: boolean;
    mode: number;
  };
  timeScale: {
    timeVisible: boolean;
    secondsVisible: boolean;
  };
}

export const DEFAULT_CONFIG: ChartConfig = {
  version: '1.0.0',
  symbol: '',
  timeframe: '1h',
  theme: 'dark',
  indicators: [],
  annotations: {
    lines: [],
    markers: [],
    rectangles: [],
    texts: [],
  },
};

export interface ThemeColors {
  background: string;
  text: string;
  grid: string;
  upColor: string;
  downColor: string;
  borderUp: string;
  borderDown: string;
  wickUp: string;
  wickDown: string;
  crosshair: string;
  volume: {
    up: string;
    down: string;
  };
}

export const DARK_THEME: ThemeColors = {
  background: '#1a1a2e',
  text: '#d1d4dc',
  grid: '#2a2a3e',
  upColor: '#26a69a',
  downColor: '#ef5350',
  borderUp: '#26a69a',
  borderDown: '#ef5350',
  wickUp: '#26a69a',
  wickDown: '#ef5350',
  crosshair: '#758696',
  volume: {
    up: 'rgba(38, 166, 154, 0.5)',
    down: 'rgba(239, 83, 80, 0.5)',
  },
};

export const LIGHT_THEME: ThemeColors = {
  background: '#ffffff',
  text: '#191919',
  grid: '#e1e3eb',
  upColor: '#089981',
  downColor: '#f23645',
  borderUp: '#089981',
  borderDown: '#f23645',
  wickUp: '#089981',
  wickDown: '#f23645',
  crosshair: '#9598a1',
  volume: {
    up: 'rgba(8, 153, 129, 0.5)',
    down: 'rgba(242, 54, 69, 0.5)',
  },
};
