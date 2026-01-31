import Papa from 'papaparse';
import type { OHLCVData, CandleData, VolumeData } from '../types';
import type { Time } from 'lightweight-charts';

export interface CSVParseResult {
  data: OHLCVData[];
  hasVolume: boolean;
  hasSignal: boolean;
  symbol?: string;
  timeframe?: string;
}

interface ColumnMapping {
  timestamp: string;
  open: string;
  high: string;
  low: string;
  close: string;
  volume?: string;
  signal?: string;
}

const TIMESTAMP_ALIASES = ['timestamp', 'time', 'date', 'datetime', 't', 'ts'];
const OPEN_ALIASES = ['open', 'o', 'open_price', 'openprice'];
const HIGH_ALIASES = ['high', 'h', 'high_price', 'highprice', 'max'];
const LOW_ALIASES = ['low', 'l', 'low_price', 'lowprice', 'min'];
const CLOSE_ALIASES = ['close', 'c', 'close_price', 'closeprice', 'last'];
const VOLUME_ALIASES = ['volume', 'v', 'vol', 'qty', 'quantity'];
const SIGNAL_ALIASES = ['signal', 'sig', 'marker', 'label', 'extreme', 'extremes'];

function findColumn(headers: string[], aliases: string[]): string | undefined {
  const lowerHeaders = headers.map(h => h.toLowerCase().trim());
  for (const alias of aliases) {
    const index = lowerHeaders.indexOf(alias);
    if (index !== -1) {
      return headers[index];
    }
  }
  return undefined;
}

function detectColumnMapping(headers: string[]): ColumnMapping {
  const timestamp = findColumn(headers, TIMESTAMP_ALIASES);
  const open = findColumn(headers, OPEN_ALIASES);
  const high = findColumn(headers, HIGH_ALIASES);
  const low = findColumn(headers, LOW_ALIASES);
  const close = findColumn(headers, CLOSE_ALIASES);
  const volume = findColumn(headers, VOLUME_ALIASES);
  const signal = findColumn(headers, SIGNAL_ALIASES);

  if (!timestamp || !open || !high || !low || !close) {
    throw new Error(
      `Missing required columns. Found: ${headers.join(', ')}. ` +
      `Required: timestamp/time/date, open, high, low, close`
    );
  }

  return { timestamp, open, high, low, close, volume, signal };
}

function parseTimestamp(value: string | number): number {
  if (typeof value === 'number') {
    // Unix timestamp: si es en segundos (menor a año 2100 en ms)
    return value > 10000000000 ? Math.floor(value / 1000) : value;
  }

  const str = String(value).trim();

  // ISO 8601 o formato de fecha
  const date = new Date(str);
  if (!isNaN(date.getTime())) {
    return Math.floor(date.getTime() / 1000);
  }

  // Unix timestamp como string
  const num = Number(str);
  if (!isNaN(num)) {
    return num > 10000000000 ? Math.floor(num / 1000) : num;
  }

  throw new Error(`Cannot parse timestamp: ${value}`);
}

function parseNumber(value: string | number): number {
  if (typeof value === 'number') return value;
  const num = parseFloat(String(value).replace(/,/g, ''));
  if (isNaN(num)) {
    throw new Error(`Cannot parse number: ${value}`);
  }
  return num;
}

export async function parseCSVFile(file: File): Promise<CSVParseResult> {
  return new Promise((resolve, reject) => {
    Papa.parse(file, {
      header: true,
      skipEmptyLines: true,
      complete: (results) => {
        try {
          const parsed = processCSVData(results.data as Record<string, unknown>[]);
          resolve(parsed);
        } catch (error) {
          reject(error);
        }
      },
      error: (error: Error) => {
        reject(new Error(`CSV parse error: ${error.message}`));
      },
    });
  });
}

export async function parseCSVString(csvString: string): Promise<CSVParseResult> {
  return new Promise((resolve, reject) => {
    Papa.parse(csvString, {
      header: true,
      skipEmptyLines: true,
      complete: (results) => {
        try {
          const parsed = processCSVData(results.data as Record<string, unknown>[]);
          resolve(parsed);
        } catch (error) {
          reject(error);
        }
      },
      error: (error: Error) => {
        reject(new Error(`CSV parse error: ${error.message}`));
      },
    });
  });
}

function parseSignal(value: unknown): -1 | 0 | 1 | undefined {
  if (value === undefined || value === null || value === '') {
    return undefined;
  }
  const num = typeof value === 'number' ? value : parseInt(String(value), 10);
  if (num === -1 || num === 0 || num === 1) {
    return num as -1 | 0 | 1;
  }
  return undefined;
}

function processCSVData(rows: Record<string, unknown>[]): CSVParseResult {
  if (rows.length === 0) {
    throw new Error('CSV file is empty');
  }

  const headers = Object.keys(rows[0]);
  const mapping = detectColumnMapping(headers);
  const hasVolume = !!mapping.volume;
  const hasSignal = !!mapping.signal;

  const data: OHLCVData[] = rows.map((row, index) => {
    try {
      const ohlcv: OHLCVData = {
        timestamp: parseTimestamp(row[mapping.timestamp] as string | number),
        open: parseNumber(row[mapping.open] as string | number),
        high: parseNumber(row[mapping.high] as string | number),
        low: parseNumber(row[mapping.low] as string | number),
        close: parseNumber(row[mapping.close] as string | number),
      };

      if (hasVolume && mapping.volume) {
        ohlcv.volume = parseNumber(row[mapping.volume] as string | number);
      }

      if (hasSignal && mapping.signal) {
        const signal = parseSignal(row[mapping.signal]);
        if (signal !== undefined) {
          ohlcv.signal = signal;
        }
      }

      return ohlcv;
    } catch (err) {
      throw new Error(`Error parsing row ${index + 1}: ${(err as Error).message}`);
    }
  });

  // Ordenar por timestamp ascendente
  data.sort((a, b) => (a.timestamp as number) - (b.timestamp as number));

  return { data, hasVolume, hasSignal };
}

export function convertToCandleData(data: OHLCVData[]): CandleData[] {
  return data.map((d) => ({
    time: d.timestamp as Time,
    open: d.open,
    high: d.high,
    low: d.low,
    close: d.close,
  }));
}

export function convertToVolumeData(data: OHLCVData[], upColor: string, downColor: string): VolumeData[] {
  return data
    .filter((d) => d.volume !== undefined)
    .map((d) => ({
      time: d.timestamp as Time,
      value: d.volume!,
      color: d.close >= d.open ? upColor : downColor,
    }));
}
