import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { exportOHLCVWithMarkersAsCSV } from './persistenceService';
import type { OHLCVData, MarkerAnnotation } from '../types';
import type { Time } from 'lightweight-charts';

describe('exportOHLCVWithMarkersAsCSV', () => {
  let createElementSpy: ReturnType<typeof vi.spyOn>;
  let revokeObjectURLSpy: ReturnType<typeof vi.spyOn>;
  let clickSpy: ReturnType<typeof vi.fn>;
  let capturedContent: string = '';
  const OriginalBlob = global.Blob;

  beforeEach(() => {
    capturedContent = '';
    clickSpy = vi.fn();

    createElementSpy = vi.spyOn(document, 'createElement').mockImplementation(() => {
      return {
        href: '',
        download: '',
        click: clickSpy,
      } as unknown as HTMLAnchorElement;
    });

    // Mock Blob using a class to capture content
    class MockBlob extends OriginalBlob {
      constructor(parts?: BlobPart[], options?: BlobPropertyBag) {
        super(parts, options);
        capturedContent = parts ? parts.map(p => String(p)).join('') : '';
      }
    }
    vi.stubGlobal('Blob', MockBlob);

    vi.spyOn(URL, 'createObjectURL').mockImplementation(() => 'blob:test-url');
    revokeObjectURLSpy = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {});
    vi.spyOn(document.body, 'appendChild').mockImplementation((node) => node);
    vi.spyOn(document.body, 'removeChild').mockImplementation((node) => node);
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.stubGlobal('Blob', OriginalBlob);
  });

  it('should create CSV with correct headers', () => {
    const data: OHLCVData[] = [
      { timestamp: 1000, open: 100, high: 110, low: 95, close: 105, volume: 1000 },
    ];
    const markers: MarkerAnnotation[] = [];

    exportOHLCVWithMarkersAsCSV(data, markers, 'test.csv');

    const lines = capturedContent.split('\n');
    expect(lines[0]).toBe('timestamp,open,high,low,close,volume,marker');
  });

  it('should include marker type in corresponding row', () => {
    const data: OHLCVData[] = [
      { timestamp: 1000, open: 100, high: 110, low: 95, close: 105, volume: 1000 },
      { timestamp: 2000, open: 105, high: 115, low: 100, close: 110, volume: 1500 },
      { timestamp: 3000, open: 110, high: 120, low: 105, close: 108, volume: 800 },
    ];

    const markers: MarkerAnnotation[] = [
      {
        id: '1',
        time: 1000 as Time,
        price: 94,
        shape: 'arrowUp',
        color: '#4CAF50',
        size: 2,
        tradeType: 'entry',
      },
      {
        id: '2',
        time: 3000 as Time,
        price: 121,
        shape: 'arrowDown',
        color: '#EF5350',
        size: 2,
        tradeType: 'exit',
      },
    ];

    exportOHLCVWithMarkersAsCSV(data, markers, 'test.csv');

    const lines = capturedContent.split('\n');

    // Row 1: should have 'entry' marker
    expect(lines[1]).toBe('1000,100,110,95,105,1000,entry');
    // Row 2: no marker
    expect(lines[2]).toBe('2000,105,115,100,110,1500,');
    // Row 3: should have 'exit' marker
    expect(lines[3]).toBe('3000,110,120,105,108,800,exit');
  });

  it('should handle data without volume', () => {
    const data: OHLCVData[] = [
      { timestamp: 1000, open: 100, high: 110, low: 95, close: 105 },
    ];
    const markers: MarkerAnnotation[] = [];

    exportOHLCVWithMarkersAsCSV(data, markers, 'test.csv');

    const lines = capturedContent.split('\n');
    expect(lines[1]).toBe('1000,100,110,95,105,,');
  });

  it('should ignore markers without tradeType', () => {
    const data: OHLCVData[] = [
      { timestamp: 1000, open: 100, high: 110, low: 95, close: 105, volume: 1000 },
    ];

    const markers: MarkerAnnotation[] = [
      {
        id: '1',
        time: 1000 as Time,
        price: 100,
        shape: 'circle', // Regular marker, not trade marker
        color: '#FFEB3B',
        size: 2,
        // No tradeType
      },
    ];

    exportOHLCVWithMarkersAsCSV(data, markers, 'test.csv');

    const lines = capturedContent.split('\n');
    // Should not include marker type since tradeType is not set
    expect(lines[1]).toBe('1000,100,110,95,105,1000,');
  });

  it('should trigger download with correct filename', () => {
    const data: OHLCVData[] = [
      { timestamp: 1000, open: 100, high: 110, low: 95, close: 105, volume: 1000 },
    ];
    const markers: MarkerAnnotation[] = [];

    exportOHLCVWithMarkersAsCSV(data, markers, 'BTCUSDT_1h_2024-01-15_with_markers.csv');

    expect(createElementSpy).toHaveBeenCalledWith('a');
    expect(clickSpy).toHaveBeenCalled();
    expect(revokeObjectURLSpy).toHaveBeenCalledWith('blob:test-url');
  });

  it('should handle empty data', () => {
    const data: OHLCVData[] = [];
    const markers: MarkerAnnotation[] = [];

    exportOHLCVWithMarkersAsCSV(data, markers, 'test.csv');

    const lines = capturedContent.split('\n');
    // Only header, no data rows
    expect(lines).toHaveLength(1);
    expect(lines[0]).toBe('timestamp,open,high,low,close,volume,marker');
  });
});
