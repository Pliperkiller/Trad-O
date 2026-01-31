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

interface ProbabilityPanelProps {
  data: IndicatorResult[];
  type: 'probMinimo' | 'probMaximo';
  color?: string;
  theme: ThemeColors;
  height?: number;
  thresholds?: number[];
  visibleTimeRange?: TimeRange | null;
  onVisibleTimeRangeChange?: (range: TimeRange | null) => void;
}

const DEFAULT_COLORS = {
  probMinimo: '#4CAF50',  // Green for buy signals
  probMaximo: '#F44336',  // Red for sell signals
};

const DEFAULT_THRESHOLDS = {
  probMinimo: [70, 80],   // Low and high threshold for min detection
  probMaximo: [70, 75],   // Low and high threshold for max detection
};

export function ProbabilityPanel({
  data,
  type,
  color,
  theme,
  height = 120,
  thresholds,
  visibleTimeRange,
  onVisibleTimeRangeChange,
}: ProbabilityPanelProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<'Line'> | null>(null);
  const lowThresholdLineRef = useRef<ISeriesApi<'Line'> | null>(null);
  const highThresholdLineRef = useRef<ISeriesApi<'Line'> | null>(null);
  const isUpdatingRange = useRef(false);

  const effectiveColor = color || DEFAULT_COLORS[type];
  const effectiveThresholds = thresholds || DEFAULT_THRESHOLDS[type];
  const [lowThreshold, highThreshold] = effectiveThresholds;

  const label = type === 'probMinimo' ? 'P(Min)' : 'P(Max)';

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
        scaleMargins: { top: 0.05, bottom: 0.05 },
        autoScale: false,
      },
      timeScale: {
        visible: false,
      },
      crosshair: {
        horzLine: { visible: false },
        vertLine: { visible: false },
      },
    });

    // Set fixed scale 0-100%
    chart.priceScale('right').applyOptions({
      autoScale: false,
    });

    // Low threshold line (dashed, lighter)
    const lowLine = chart.addSeries(LineSeries, {
      color: `${effectiveColor}66`, // 40% opacity
      lineWidth: 1,
      lineStyle: 2, // Dashed
      priceLineVisible: false,
      lastValueVisible: false,
    });
    lowThresholdLineRef.current = lowLine;

    // High threshold line (dotted, more visible)
    const highLine = chart.addSeries(LineSeries, {
      color: `${effectiveColor}AA`, // 67% opacity
      lineWidth: 1,
      lineStyle: 3, // Dotted
      priceLineVisible: false,
      lastValueVisible: false,
    });
    highThresholdLineRef.current = highLine;

    // Main probability series
    const probSeries = chart.addSeries(LineSeries, {
      color: effectiveColor,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
    });

    chartRef.current = chart;
    seriesRef.current = probSeries;

    // Subscribe to visible time range changes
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
  }, [theme, height, effectiveColor, onVisibleTimeRangeChange]);

  // Update threshold lines when data or thresholds change
  useEffect(() => {
    if (data.length > 0) {
      // Filter valid times only
      const validTimes = data
        .filter((d) => d.time != null)
        .map((d) => d.time);

      if (validTimes.length > 0) {
        if (lowThresholdLineRef.current && lowThreshold !== undefined) {
          lowThresholdLineRef.current.setData(
            validTimes.map((t) => ({ time: t, value: lowThreshold })) as LineData[]
          );
        }
        if (highThresholdLineRef.current && highThreshold !== undefined) {
          highThresholdLineRef.current.setData(
            validTimes.map((t) => ({ time: t, value: highThreshold })) as LineData[]
          );
        }
      }
    }
  }, [data, lowThreshold, highThreshold]);

  // Update probability data
  useEffect(() => {
    if (seriesRef.current && data.length > 0) {
      // Filter out any invalid data points (null time or value)
      const validData = data.filter(
        (d) => d.time != null && d.value != null && !isNaN(d.value)
      );

      if (validData.length > 0) {
        seriesRef.current.setData(validData as LineData[]);

        // Ensure scale covers 0-100
        if (chartRef.current) {
          chartRef.current.priceScale('right').applyOptions({
            autoScale: false,
          });
        }
      }
    }
  }, [data]);

  // Update color when it changes
  useEffect(() => {
    if (seriesRef.current) {
      seriesRef.current.applyOptions({ color: effectiveColor });
    }
  }, [effectiveColor]);

  // Sync visible range with main chart
  useEffect(() => {
    // Only sync if we have chart, data, and valid time range
    if (
      chartRef.current &&
      data.length > 0 &&
      visibleTimeRange &&
      visibleTimeRange.from != null &&
      visibleTimeRange.to != null
    ) {
      isUpdatingRange.current = true;
      try {
        chartRef.current.timeScale().setVisibleRange({
          from: visibleTimeRange.from,
          to: visibleTimeRange.to,
        });
      } catch (e) {
        // Ignore errors when range is invalid (e.g., data not yet loaded)
        console.debug('ProbabilityPanel: Could not set visible range', e);
      }
      setTimeout(() => {
        isUpdatingRange.current = false;
      }, 50);
    }
  }, [visibleTimeRange, data.length]);

  return (
    <div className={styles.panel}>
      <div className={styles.label} style={{ color: effectiveColor }}>
        {label}
      </div>
      <div ref={containerRef} className={styles.chart} />
    </div>
  );
}
