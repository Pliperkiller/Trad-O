import { useState, useCallback } from 'react';
import type { OHLCVData, CandleData, VolumeData, ThemeColors } from '../types';
import { parseCSVFile, convertToCandleData, convertToVolumeData } from '../services/csvParser';

interface UseChartDataResult {
  data: OHLCVData[];
  candleData: CandleData[];
  volumeData: VolumeData[];
  hasVolume: boolean;
  hasSignal: boolean;
  isLoading: boolean;
  error: string | null;
  loadCSV: (file: File) => Promise<void>;
  setData: (data: OHLCVData[]) => void;
  clear: () => void;
}

export function useChartData(theme: ThemeColors): UseChartDataResult {
  const [data, setDataInternal] = useState<OHLCVData[]>([]);
  const [hasVolume, setHasVolume] = useState(false);
  const [hasSignal, setHasSignal] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadCSV = useCallback(async (file: File) => {
    setIsLoading(true);
    setError(null);

    try {
      const result = await parseCSVFile(file);
      setDataInternal(result.data);
      setHasVolume(result.hasVolume);
      setHasSignal(result.hasSignal);
    } catch (e) {
      setError((e as Error).message);
      setDataInternal([]);
      setHasVolume(false);
      setHasSignal(false);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const setData = useCallback((newData: OHLCVData[]) => {
    setDataInternal(newData);
    setHasVolume(newData.some((d) => d.volume !== undefined));
    setHasSignal(newData.some((d) => d.signal !== undefined));
    setError(null);
  }, []);

  const clear = useCallback(() => {
    setDataInternal([]);
    setHasVolume(false);
    setHasSignal(false);
    setError(null);
  }, []);

  const candleData = convertToCandleData(data);
  const volumeData = hasVolume
    ? convertToVolumeData(data, theme.volume.up, theme.volume.down)
    : [];

  return {
    data,
    candleData,
    volumeData,
    hasVolume,
    hasSignal,
    isLoading,
    error,
    loadCSV,
    setData,
    clear,
  };
}
