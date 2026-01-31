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
import type { ThemeColors, IndicatorResult } from '../../types';
import styles from './IndicatorPanels.module.css';

interface TimeRange {
  from: Time;
  to: Time;
}

interface OBVPanelProps {
  data: IndicatorResult[];
  color?: string;
  theme: ThemeColors;
  height?: number;
  visibleTimeRange?: TimeRange | null;
  onVisibleTimeRangeChange?: (range: TimeRange | null) => void;
}

export function OBVPanel({
  data,
  color = '#795548',
  theme,
  height = 150,
  visibleTimeRange,
  onVisibleTimeRangeChange,
}: OBVPanelProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<'Line'> | null>(null);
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

    // Serie OBV
    const obvSeries = chart.addSeries(LineSeries, {
      color,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
    });

    chartRef.current = chart;
    seriesRef.current = obvSeries;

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
      seriesRef.current.setData(data as LineData[]);
    }
  }, [data]);

  useEffect(() => {
    if (seriesRef.current) {
      seriesRef.current.applyOptions({ color });
    }
  }, [color]);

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
      <div className={styles.label}>OBV</div>
      <div ref={containerRef} className={styles.chart} />
    </div>
  );
}
