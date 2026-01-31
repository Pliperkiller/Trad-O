import { useEffect, useRef } from 'react';
import {
  createChart,
  HistogramSeries,
  type IChartApi,
  type ISeriesApi,
  type HistogramData,
  type Time,
  ColorType,
} from 'lightweight-charts';
import type { ThemeColors, VolumeResult } from '../../types';
import styles from './IndicatorPanels.module.css';

interface TimeRange {
  from: Time;
  to: Time;
}

interface VolumePanelProps {
  data: VolumeResult[];
  theme: ThemeColors;
  height?: number;
  visibleTimeRange?: TimeRange | null;
  onVisibleTimeRangeChange?: (range: TimeRange | null) => void;
}

export function VolumePanel({
  data,
  theme,
  height = 120,
  visibleTimeRange,
  onVisibleTimeRangeChange,
}: VolumePanelProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<'Histogram'> | null>(null);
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

    // Serie de volumen como histograma
    const volumeSeries = chart.addSeries(HistogramSeries, {
      priceLineVisible: false,
      lastValueVisible: true,
      priceFormat: {
        type: 'volume',
      },
    });

    chartRef.current = chart;
    seriesRef.current = volumeSeries;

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
    if (seriesRef.current && data.length > 0) {
      // Convertir datos de volumen a formato de histograma con colores
      const histogramData: HistogramData[] = data.map((d) => ({
        time: d.time,
        value: d.value,
        color: d.color || '#26A69A',
      }));
      seriesRef.current.setData(histogramData);
    }
  }, [data]);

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
      <div className={styles.label}>VOL</div>
      <div ref={containerRef} className={styles.chart} />
    </div>
  );
}
