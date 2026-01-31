import { describe, it, expect } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { useAnnotations } from './useAnnotations';
import type { Time } from 'lightweight-charts';

describe('useAnnotations - addTradeMarker', () => {
  it('should add entry marker below candle low', () => {
    const { result } = renderHook(() => useAnnotations());

    const time = 1000 as Time;
    const candleLow = 100;
    const candleHigh = 110;

    act(() => {
      result.current.addTradeMarker(time, candleLow, candleHigh, 'entry');
    });

    const markers = result.current.annotations.markers;
    expect(markers).toHaveLength(1);

    const marker = markers[0];
    expect(marker.time).toBe(time);
    expect(marker.price).toBeLessThan(candleLow); // Entry marker should be below low
    expect(marker.shape).toBe('arrowUp');
    expect(marker.color).toBe('#4CAF50'); // Green
    expect(marker.tradeType).toBe('entry');
  });

  it('should add exit marker above candle high', () => {
    const { result } = renderHook(() => useAnnotations());

    const time = 2000 as Time;
    const candleLow = 95;
    const candleHigh = 105;

    act(() => {
      result.current.addTradeMarker(time, candleLow, candleHigh, 'exit');
    });

    const markers = result.current.annotations.markers;
    expect(markers).toHaveLength(1);

    const marker = markers[0];
    expect(marker.time).toBe(time);
    expect(marker.price).toBeGreaterThan(candleHigh); // Exit marker should be above high
    expect(marker.shape).toBe('arrowDown');
    expect(marker.color).toBe('#EF5350'); // Red
    expect(marker.tradeType).toBe('exit');
  });

  it('should calculate offset based on candle range', () => {
    const { result } = renderHook(() => useAnnotations());

    const time = 1000 as Time;
    const candleLow = 100;
    const candleHigh = 120; // Range of 20

    act(() => {
      result.current.addTradeMarker(time, candleLow, candleHigh, 'entry');
    });

    const marker = result.current.annotations.markers[0];
    const range = candleHigh - candleLow; // 20
    const expectedOffset = Math.max(range * 0.3, (candleHigh + candleLow) / 2 * 0.002);
    const expectedPrice = candleLow - expectedOffset;

    expect(marker.price).toBeCloseTo(expectedPrice, 5);
  });

  it('should add multiple markers', () => {
    const { result } = renderHook(() => useAnnotations());

    act(() => {
      result.current.addTradeMarker(1000 as Time, 100, 110, 'entry');
      result.current.addTradeMarker(2000 as Time, 105, 115, 'exit');
      result.current.addTradeMarker(3000 as Time, 108, 118, 'entry');
    });

    const markers = result.current.annotations.markers;
    expect(markers).toHaveLength(3);
    expect(markers[0].tradeType).toBe('entry');
    expect(markers[1].tradeType).toBe('exit');
    expect(markers[2].tradeType).toBe('entry');
  });

  it('should return unique id for each marker', () => {
    const { result } = renderHook(() => useAnnotations());

    let id1: string = '';
    let id2: string = '';

    act(() => {
      id1 = result.current.addTradeMarker(1000 as Time, 100, 110, 'entry');
      id2 = result.current.addTradeMarker(2000 as Time, 105, 115, 'exit');
    });

    expect(id1).toBeTruthy();
    expect(id2).toBeTruthy();
    expect(id1).not.toBe(id2);
  });
});
