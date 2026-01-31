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

interface RSIPanelProps {
  data: IndicatorResult[];
  color?: string;
  theme: ThemeColors;
  height?: number;
  overbought?: number;
  oversold?: number;
  sellThreshold?: number;
  visibleTimeRange?: TimeRange | null;
  onVisibleTimeRangeChange?: (range: TimeRange | null) => void;
}

export function RSIPanel({
  data,
  color = '#9C27B0',
  theme,
  height = 150,
  overbought = 70,
  oversold = 30,
  sellThreshold,
  visibleTimeRange,
  onVisibleTimeRangeChange,
}: RSIPanelProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<'Line'> | null>(null);
  const overboughtLineRef = useRef<ISeriesApi<'Line'> | null>(null);
  const oversoldLineRef = useRef<ISeriesApi<'Line'> | null>(null);
  const sellThresholdLineRef = useRef<ISeriesApi<'Line'> | null>(null);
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

    // Línea de sobrecompra (overbought)
    const overboughtLine = chart.addSeries(LineSeries, {
      color: 'rgba(239, 83, 80, 0.5)',
      lineWidth: 1,
      lineStyle: 2,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    overboughtLineRef.current = overboughtLine;

    // Línea de sobreventa (oversold)
    const oversoldLine = chart.addSeries(LineSeries, {
      color: 'rgba(38, 166, 154, 0.5)',
      lineWidth: 1,
      lineStyle: 2,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    oversoldLineRef.current = oversoldLine;

    // Línea de sell threshold (opcional, punteada naranja)
    const sellThresholdLine = chart.addSeries(LineSeries, {
      color: 'rgba(255, 152, 0, 0.7)',
      lineWidth: 1,
      lineStyle: 3, // Dotted
      priceLineVisible: false,
      lastValueVisible: false,
    });
    sellThresholdLineRef.current = sellThresholdLine;

    // Serie RSI
    const rsiSeries = chart.addSeries(LineSeries, {
      color,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
    });

    chartRef.current = chart;
    seriesRef.current = rsiSeries;

    // Suscribirse a cambios de rango visible (basado en TIEMPO, no índices)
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

  // Actualizar líneas de referencia cuando cambian los valores o los datos
  useEffect(() => {
    if (data.length > 0) {
      const times = data.map((d) => d.time);

      if (overboughtLineRef.current) {
        overboughtLineRef.current.setData(times.map((t) => ({ time: t, value: overbought })) as LineData[]);
      }
      if (oversoldLineRef.current) {
        oversoldLineRef.current.setData(times.map((t) => ({ time: t, value: oversold })) as LineData[]);
      }
      if (sellThresholdLineRef.current) {
        if (sellThreshold && sellThreshold > 0) {
          sellThresholdLineRef.current.setData(times.map((t) => ({ time: t, value: sellThreshold })) as LineData[]);
        } else {
          sellThresholdLineRef.current.setData([]);
        }
      }
    }
  }, [data, overbought, oversold, sellThreshold]);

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

  // Sincronizar rango visible con el gráfico principal (usando TIEMPO, no índices)
  useEffect(() => {
    if (chartRef.current && visibleTimeRange) {
      isUpdatingRange.current = true;
      chartRef.current.timeScale().setVisibleRange({
        from: visibleTimeRange.from,
        to: visibleTimeRange.to,
      });
      // Reset flag después de un pequeño delay
      setTimeout(() => {
        isUpdatingRange.current = false;
      }, 50);
    }
  }, [visibleTimeRange]);

  return (
    <div className={styles.panel}>
      <div className={styles.label}>RSI</div>
      <div ref={containerRef} className={styles.chart} />
    </div>
  );
}
