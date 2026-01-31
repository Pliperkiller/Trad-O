import { useEffect, useRef } from 'react';
import {
  createChart,
  LineSeries,
  type IChartApi,
  type ISeriesApi,
  type LineData,
  type Time,
  ColorType,
} from 'lightweight-charts';
import type { ThemeColors, ADXResult } from '../../types';
import styles from './IndicatorPanels.module.css';

interface TimeRange {
  from: Time;
  to: Time;
}

interface ADXPanelProps {
  data: ADXResult[];
  theme: ThemeColors;
  height?: number;
  adxColor?: string;
  plusDiColor?: string;
  minusDiColor?: string;
  visibleTimeRange?: TimeRange | null;
  onVisibleTimeRangeChange?: (range: TimeRange | null) => void;
}

export function ADXPanel({
  data,
  theme,
  height = 150,
  adxColor = '#009688',
  plusDiColor = '#26A69A',
  minusDiColor = '#EF5350',
  visibleTimeRange,
  onVisibleTimeRangeChange,
}: ADXPanelProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const adxSeriesRef = useRef<ISeriesApi<'Line'> | null>(null);
  const plusDiSeriesRef = useRef<ISeriesApi<'Line'> | null>(null);
  const minusDiSeriesRef = useRef<ISeriesApi<'Line'> | null>(null);
  const referenceLineRef = useRef<ISeriesApi<'Line'> | null>(null);
  const isUpdatingRange = useRef(false);

  useEffect(() => {
    if (!containerRef.current) return;

    const chart = createChart(containerRef.current, {
      height,
      layout: {
        background: { type: ColorType.Solid, color: theme.background },
        textColor: theme.text,
      },
      grid: {
        vertLines: { color: theme.grid },
        horzLines: { color: theme.grid },
      },
      rightPriceScale: {
        borderColor: theme.grid,
        scaleMargins: { top: 0.1, bottom: 0.1 },
      },
      timeScale: {
        visible: false,
      },
      crosshair: {
        horzLine: { visible: false },
        vertLine: { visible: false },
      },
    });

    // Linea de referencia en 25 (tendencia fuerte)
    const referenceLine = chart.addSeries(LineSeries, {
      color: 'rgba(128, 128, 128, 0.5)',
      lineWidth: 1,
      lineStyle: 2,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    referenceLineRef.current = referenceLine;

    // Linea +DI (verde)
    const plusDiSeries = chart.addSeries(LineSeries, {
      color: plusDiColor,
      lineWidth: 1,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    plusDiSeriesRef.current = plusDiSeries;

    // Linea -DI (roja)
    const minusDiSeries = chart.addSeries(LineSeries, {
      color: minusDiColor,
      lineWidth: 1,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    minusDiSeriesRef.current = minusDiSeries;

    // Linea ADX (principal)
    const adxSeries = chart.addSeries(LineSeries, {
      color: adxColor,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
    });
    adxSeriesRef.current = adxSeries;

    chartRef.current = chart;

    if (onVisibleTimeRangeChange) {
      chart.timeScale().subscribeVisibleTimeRangeChange((range) => {
        if (!isUpdatingRange.current && range) {
          onVisibleTimeRangeChange({ from: range.from as Time, to: range.to as Time });
        }
      });
    }

    const resizeObserver = new ResizeObserver((entries) => {
      const { width } = entries[0].contentRect;
      chart.applyOptions({ width });
    });
    resizeObserver.observe(containerRef.current);

    return () => {
      resizeObserver.disconnect();
      chart.remove();
    };
  }, [theme, height, onVisibleTimeRangeChange]);

  useEffect(() => {
    if (!data.length) return;

    const times = data.map((d) => d.time);

    // Linea de referencia en 25
    if (referenceLineRef.current) {
      referenceLineRef.current.setData(times.map((t) => ({ time: t, value: 25 })) as LineData[]);
    }

    if (adxSeriesRef.current) {
      adxSeriesRef.current.setData(
        data.map((d) => ({ time: d.time, value: d.adx })) as LineData[]
      );
    }

    if (plusDiSeriesRef.current) {
      plusDiSeriesRef.current.setData(
        data.map((d) => ({ time: d.time, value: d.plusDi })) as LineData[]
      );
    }

    if (minusDiSeriesRef.current) {
      minusDiSeriesRef.current.setData(
        data.map((d) => ({ time: d.time, value: d.minusDi })) as LineData[]
      );
    }
  }, [data]);

  useEffect(() => {
    if (adxSeriesRef.current) {
      adxSeriesRef.current.applyOptions({ color: adxColor });
    }
    if (plusDiSeriesRef.current) {
      plusDiSeriesRef.current.applyOptions({ color: plusDiColor });
    }
    if (minusDiSeriesRef.current) {
      minusDiSeriesRef.current.applyOptions({ color: minusDiColor });
    }
  }, [adxColor, plusDiColor, minusDiColor]);

  useEffect(() => {
    if (chartRef.current && visibleTimeRange) {
      isUpdatingRange.current = true;
      chartRef.current.timeScale().setVisibleRange({
        from: visibleTimeRange.from,
        to: visibleTimeRange.to,
      });
      setTimeout(() => {
        isUpdatingRange.current = false;
      }, 50);
    }
  }, [visibleTimeRange]);

  return (
    <div className={styles.panel}>
      <div className={styles.label}>ADX</div>
      <div ref={containerRef} className={styles.chart} />
    </div>
  );
}
