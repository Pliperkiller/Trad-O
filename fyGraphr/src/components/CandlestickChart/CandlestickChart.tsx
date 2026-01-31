import { useRef, useImperativeHandle, forwardRef } from 'react';
import type { Time } from 'lightweight-charts';
import { useCandlestickChart, type OHLCVCrosshairData, type ChartMarker, type LogicalRange } from './useCandlestickChart';
export type { LogicalRange } from './useCandlestickChart';
import type { CandleData, VolumeData, TimeSeriesData, ThemeColors } from '../../types';
import styles from './CandlestickChart.module.css';

export interface CandlestickChartRef {
  setCandleData: (data: CandleData[]) => void;
  setVolumeData: (data: VolumeData[]) => void;
  setLineData: (id: string, data: TimeSeriesData[], color: string, lineWidth?: number) => void;
  setProbabilityData: (id: string, data: TimeSeriesData[], color: string, lineWidth?: number) => void;
  removeLine: (id: string) => void;
  addPriceLine: (id: string, price: number, color: string, lineWidth?: number, lineStyle?: number, title?: string) => void;
  removePriceLine: (id: string) => void;
  clearAllPriceLines: () => void;
  setMarkers: (markers: ChartMarker[]) => void;
  clearMarkers: () => void;
  timeToCoordinate: (time: Time) => number | null;
  priceToCoordinate: (price: number) => number | null;
  coordinatesToPriceAndTime: (x: number, y: number) => { time: Time; price: number } | null;
  getBarSpacing: () => number;
  getChartDimensions: () => { width: number; height: number } | null;
  getContainerElement: () => HTMLDivElement | null;
  fitContent: () => void;
  setVisibleRange: (from: Time, to: Time) => void;
  setVisibleLogicalRange: (range: LogicalRange) => void;
  zoomIn: () => void;
  zoomOut: () => void;
  // Osciladores integrados
  setRSIData: (data: TimeSeriesData[], color: string, overbought?: number, oversold?: number, sellThreshold?: number) => void;
  removeRSI: () => void;
  setOscillatorData: (id: string, data: Array<{ data: TimeSeriesData[]; color: string; lineWidth?: number }>, options?: {
    upperLine?: number;
    lowerLine?: number;
    upperLineColor?: string;
    lowerLineColor?: string;
  }) => void;
  removeOscillator: (id: string) => void;
}

interface CandlestickChartProps {
  theme: ThemeColors;
  showVolume?: boolean;
  onCrosshairMove?: (data: OHLCVCrosshairData | null) => void;
  onVisibleRangeChange?: (from: Time, to: Time) => void;
  onVisibleLogicalRangeChange?: (range: LogicalRange) => void;
  onClick?: (time: Time, price: number) => void;
  className?: string;
}

export const CandlestickChart = forwardRef<CandlestickChartRef, CandlestickChartProps>(
  function CandlestickChart(props, ref) {
    const { theme, showVolume = true, onCrosshairMove, onVisibleRangeChange, onVisibleLogicalRangeChange, onClick, className } = props;

    const containerRef = useRef<HTMLDivElement>(null);

    const {
      isReady,
      setCandleData,
      setVolumeData,
      setLineData,
      setProbabilityData,
      removeLine,
      addPriceLine,
      removePriceLine,
      clearAllPriceLines,
      setMarkers,
      clearMarkers,
      timeToCoordinate,
      priceToCoordinate,
      coordinatesToPriceAndTime,
      getBarSpacing,
      getChartDimensions,
      fitContent,
      setVisibleRange,
      setVisibleLogicalRange,
      zoomIn,
      zoomOut,
      setRSIData,
      removeRSI,
      setOscillatorData,
      removeOscillator,
    } = useCandlestickChart(containerRef, {
      theme,
      showVolume,
      onCrosshairMove,
      onVisibleRangeChange,
      onVisibleLogicalRangeChange,
      onClick,
    });

    useImperativeHandle(
      ref,
      () => ({
        setCandleData,
        setVolumeData,
        setLineData,
        setProbabilityData,
        removeLine,
        addPriceLine,
        removePriceLine,
        clearAllPriceLines,
        setMarkers,
        clearMarkers,
        timeToCoordinate,
        priceToCoordinate,
        coordinatesToPriceAndTime,
        getBarSpacing,
        getChartDimensions,
        getContainerElement: () => containerRef.current,
        fitContent,
        setVisibleRange,
        setVisibleLogicalRange,
        zoomIn,
        zoomOut,
        setRSIData,
        removeRSI,
        setOscillatorData,
        removeOscillator,
      }),
      [setCandleData, setVolumeData, setLineData, setProbabilityData, removeLine, addPriceLine, removePriceLine, clearAllPriceLines, setMarkers, clearMarkers, timeToCoordinate, priceToCoordinate, coordinatesToPriceAndTime, getBarSpacing, getChartDimensions, fitContent, setVisibleRange, setVisibleLogicalRange, zoomIn, zoomOut, setRSIData, removeRSI, setOscillatorData, removeOscillator]
    );

    return (
      <div
        ref={containerRef}
        className={`${styles.container} ${className || ''}`}
        data-ready={isReady}
      />
    );
  }
);
