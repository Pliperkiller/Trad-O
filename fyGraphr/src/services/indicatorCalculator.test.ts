import { describe, it, expect } from 'vitest';
import { calculateVolume } from './indicatorCalculator';
import type { OHLCVData } from '../types';

describe('calculateVolume', () => {
  it('should return empty array for empty data', () => {
    const result = calculateVolume([]);
    expect(result).toEqual([]);
  });

  it('should calculate volume with correct colors based on candle direction', () => {
    const data: OHLCVData[] = [
      { timestamp: 1000, open: 100, high: 110, low: 95, close: 105, volume: 1000 }, // Bullish (close > open)
      { timestamp: 2000, open: 105, high: 108, low: 98, close: 100, volume: 1500 }, // Bearish (close < open)
      { timestamp: 3000, open: 100, high: 105, low: 99, close: 100, volume: 800 },  // Neutral (close = open)
    ];

    const result = calculateVolume(data);

    expect(result).toHaveLength(3);

    // First candle: bullish (green)
    expect(result[0].time).toBe(1000);
    expect(result[0].value).toBe(1000);
    expect(result[0].color).toBe('#26A69A'); // Green

    // Second candle: bearish (red)
    expect(result[1].time).toBe(2000);
    expect(result[1].value).toBe(1500);
    expect(result[1].color).toBe('#EF5350'); // Red

    // Third candle: neutral (close = open, treated as bullish)
    expect(result[2].time).toBe(3000);
    expect(result[2].value).toBe(800);
    expect(result[2].color).toBe('#26A69A'); // Green (close >= open)
  });

  it('should handle data without volume (undefined)', () => {
    const data: OHLCVData[] = [
      { timestamp: 1000, open: 100, high: 110, low: 95, close: 105 }, // No volume
    ];

    const result = calculateVolume(data);

    expect(result).toHaveLength(1);
    expect(result[0].value).toBe(0);
  });

  it('should preserve timestamp format', () => {
    const data: OHLCVData[] = [
      { timestamp: '2024-01-15', open: 100, high: 110, low: 95, close: 105, volume: 1000 },
    ];

    const result = calculateVolume(data);

    expect(result[0].time).toBe('2024-01-15');
  });
});
