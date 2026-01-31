import { useEffect, useRef, useCallback, useState } from 'react';
import {
  createChart,
  CandlestickSeries,
  HistogramSeries,
  LineSeries,
  createSeriesMarkers,
  type IChartApi,
  type ISeriesApi,
  type CandlestickData,
  type HistogramData,
  type LineData,
  type Time,
  type Logical,
  type IPriceLine,
  type SeriesMarker,
  type ISeriesMarkersPluginApi,
  ColorType,
  CrosshairMode,
} from 'lightweight-charts';
import type { ThemeColors, CandleData, VolumeData, TimeSeriesData } from '../../types';
import { useTimezoneStore } from '../../stores/timezoneStore';
import { formatChartTime } from '../../utils/timezone';

export type MarkerShape = 'circle' | 'square' | 'arrowUp' | 'arrowDown';
export type MarkerPosition = 'aboveBar' | 'belowBar' | 'inBar';

export interface ChartMarker {
  time: Time;
  position: MarkerPosition;
  shape: MarkerShape;
  color: string;
  text?: string;
  size?: number;
}

type CandlestickSeriesApi = ISeriesApi<'Candlestick'>;
type HistogramSeriesApi = ISeriesApi<'Histogram'>;
type LineSeriesApi = ISeriesApi<'Line'>;

export interface OHLCVCrosshairData {
  time: Time;
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number;
  price: number; // Precio exacto en la posición del mouse
}

interface OscillatorPane {
  series: LineSeriesApi[];
  refLines: LineSeriesApi[];
}

interface ChartState {
  chart: IChartApi | null;
  candlestickSeries: CandlestickSeriesApi | null;
  volumeSeries: HistogramSeriesApi | null;
  lineSeries: Map<string, LineSeriesApi>;
  priceLines: Map<string, IPriceLine>;
  oscillators: Map<string, OscillatorPane>;
  markersPlugin: ISeriesMarkersPluginApi<Time> | null;
}

export interface LogicalRange {
  from: number;
  to: number;
}

interface UseCandlestickChartOptions {
  theme: ThemeColors;
  showVolume?: boolean;
  onCrosshairMove?: (data: OHLCVCrosshairData | null) => void;
  onVisibleRangeChange?: (from: Time, to: Time) => void;
  onVisibleLogicalRangeChange?: (range: LogicalRange) => void;
  onClick?: (time: Time, price: number) => void;
}

export function useCandlestickChart(
  containerRef: React.RefObject<HTMLDivElement | null>,
  options: UseCandlestickChartOptions
) {
  const chartStateRef = useRef<ChartState>({
    chart: null,
    candlestickSeries: null,
    volumeSeries: null,
    lineSeries: new Map(),
    priceLines: new Map(),
    oscillators: new Map(),
    markersPlugin: null,
  });
  const [isReady, setIsReady] = useState(false);

  // Obtener timezone del store global
  const timezone = useTimezoneStore((state) => state.timezone);

  // Usar refs para callbacks para evitar re-renders
  const callbacksRef = useRef(options);
  callbacksRef.current = options;

  const { theme, showVolume = true } = options;

  // Inicializar chart - solo se ejecuta una vez
  useEffect(() => {
    if (!containerRef.current) return;

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: theme.background },
        textColor: theme.text,
      },
      grid: {
        vertLines: { color: theme.grid },
        horzLines: { color: theme.grid },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: {
          color: theme.crosshair,
          width: 1,
          style: 3,
          labelBackgroundColor: theme.crosshair,
        },
        horzLine: {
          color: theme.crosshair,
          width: 1,
          style: 3,
          labelBackgroundColor: theme.crosshair,
        },
      },
      rightPriceScale: {
        borderColor: theme.grid,
        autoScale: true,
      },
      timeScale: {
        borderColor: theme.grid,
        timeVisible: true,
        secondsVisible: false,
      },
      handleScroll: {
        mouseWheel: true,
        pressedMouseMove: true,
        horzTouchDrag: true,
        vertTouchDrag: true,
      },
      handleScale: {
        axisPressedMouseMove: true,
        mouseWheel: true,
        pinch: true,
      },
    });

    // Serie de velas
    const candlestickSeries = chart.addSeries(CandlestickSeries, {
      upColor: theme.upColor,
      downColor: theme.downColor,
      borderUpColor: theme.borderUp,
      borderDownColor: theme.borderDown,
      wickUpColor: theme.wickUp,
      wickDownColor: theme.wickDown,
    });

    // Serie de volumen (opcional)
    let volumeSeries: HistogramSeriesApi | null = null;
    if (showVolume) {
      volumeSeries = chart.addSeries(HistogramSeries, {
        priceFormat: { type: 'volume' },
        priceScaleId: 'volume',
      });
      chart.priceScale('volume').applyOptions({
        scaleMargins: { top: 0.85, bottom: 0 },
      });
    }

    chartStateRef.current = {
      chart,
      candlestickSeries,
      volumeSeries,
      lineSeries: new Map(),
      priceLines: new Map(),
      oscillators: new Map(),
      markersPlugin: null,
    };

    // Suscribirse a crosshair - usar ref para callback
    chart.subscribeCrosshairMove((param) => {
      const callback = callbacksRef.current.onCrosshairMove;
      if (!callback) return;

      if (!param.point) {
        callback(null);
        return;
      }

      // Obtener precio exacto en la posición Y del mouse
      const mousePrice = candlestickSeries.coordinateToPrice(param.point.y);
      if (mousePrice === null) {
        callback(null);
        return;
      }

      const ohlcv = param.seriesData.get(candlestickSeries) as CandlestickData | undefined;
      const volume = volumeSeries ? param.seriesData.get(volumeSeries) as HistogramData | undefined : undefined;

      // Si tenemos tiempo directo y datos OHLCV, usar normalmente
      if (param.time && ohlcv && 'close' in ohlcv) {
        callback({
          time: param.time,
          open: ohlcv.open,
          high: ohlcv.high,
          low: ohlcv.low,
          close: ohlcv.close,
          volume: volume?.value,
          price: mousePrice,
        });
        return;
      }

      // Si el mouse está fuera del rango de velas, extrapolar el tiempo
      const logicalIndex = chart.timeScale().coordinateToLogical(param.point.x);
      if (logicalIndex === null) {
        callback(null);
        return;
      }

      const data = candlestickSeries.data();
      if (!data || data.length < 2) {
        callback(null);
        return;
      }

      // Calcular el intervalo de tiempo entre velas
      const firstTime = data[0].time as number;
      const lastTime = data[data.length - 1].time as number;
      const interval = (lastTime - firstTime) / (data.length - 1);

      // Extrapolar el tiempo basado en el índice lógico
      const extrapolatedTime = (firstTime + logicalIndex * interval) as Time;

      // Devolver datos con tiempo extrapolado (sin OHLCV real)
      // Usar el último precio conocido como referencia para OHLC
      const lastCandle = data[data.length - 1] as CandlestickData;
      callback({
        time: extrapolatedTime,
        open: lastCandle.close,
        high: lastCandle.close,
        low: lastCandle.close,
        close: lastCandle.close,
        volume: undefined,
        price: mousePrice,
      });
    });

    // Suscribirse a cambio de rango visible (time-based)
    chart.timeScale().subscribeVisibleTimeRangeChange((range) => {
      const callback = callbacksRef.current.onVisibleRangeChange;
      if (callback && range) {
        callback(range.from as Time, range.to as Time);
      }
    });

    // Suscribirse a cambio de rango lógico (index-based) - mejor para sincronización
    chart.timeScale().subscribeVisibleLogicalRangeChange((range) => {
      const callback = callbacksRef.current.onVisibleLogicalRangeChange;
      if (callback && range) {
        callback({ from: range.from, to: range.to });
      }
    });

    // Click handler para anotaciones
    chart.subscribeClick((param) => {
      const callback = callbacksRef.current.onClick;
      if (!callback || !param.point) return;

      const price = candlestickSeries.coordinateToPrice(param.point.y);
      if (price === null) return;

      // Si tenemos tiempo directo, usarlo
      if (param.time) {
        callback(param.time, price);
        return;
      }

      // Si el click está fuera del rango de velas, extrapolar el tiempo
      // usando el índice lógico y el intervalo entre velas
      const logicalIndex = chart.timeScale().coordinateToLogical(param.point.x);
      if (logicalIndex === null) return;

      const data = candlestickSeries.data();
      if (!data || data.length < 2) return;

      // Calcular el intervalo de tiempo entre velas
      const firstTime = data[0].time as number;
      const lastTime = data[data.length - 1].time as number;
      const interval = (lastTime - firstTime) / (data.length - 1);

      // Extrapolar el tiempo basado en el índice lógico
      const extrapolatedTime = (firstTime + logicalIndex * interval) as Time;
      callback(extrapolatedTime, price);
    });

    // Resize observer
    const resizeObserver = new ResizeObserver((entries) => {
      const { width, height } = entries[0].contentRect;
      chart.applyOptions({ width, height });
    });
    resizeObserver.observe(containerRef.current);

    // Middle mouse button pan handler
    let isMiddleMouseDown = false;
    let lastMouseX = 0;

    const handleMouseDown = (e: MouseEvent) => {
      if (e.button === 1) { // Middle mouse button
        e.preventDefault();
        isMiddleMouseDown = true;
        lastMouseX = e.clientX;
        containerRef.current!.style.cursor = 'grabbing';
      }
    };

    const handleMouseMove = (e: MouseEvent) => {
      if (!isMiddleMouseDown) return;

      const deltaX = e.clientX - lastMouseX;
      lastMouseX = e.clientX;

      // Get current visible range and shift it
      const timeScale = chart.timeScale();
      const logicalRange = timeScale.getVisibleLogicalRange();
      if (logicalRange) {
        // Convert pixel delta to logical units (approximate)
        const barSpacing = timeScale.options().barSpacing;
        const logicalDelta = -deltaX / barSpacing;

        timeScale.setVisibleLogicalRange({
          from: logicalRange.from + logicalDelta,
          to: logicalRange.to + logicalDelta,
        });
      }
    };

    const handleMouseUp = (e: MouseEvent) => {
      if (e.button === 1) {
        isMiddleMouseDown = false;
        containerRef.current!.style.cursor = '';
      }
    };

    // Prevent default middle click behavior (auto-scroll)
    const handleAuxClick = (e: MouseEvent) => {
      if (e.button === 1) {
        e.preventDefault();
      }
    };

    containerRef.current.addEventListener('mousedown', handleMouseDown);
    containerRef.current.addEventListener('auxclick', handleAuxClick);
    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);

    setIsReady(true);

    return () => {
      resizeObserver.disconnect();
      containerRef.current?.removeEventListener('mousedown', handleMouseDown);
      containerRef.current?.removeEventListener('auxclick', handleAuxClick);
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
      chart.remove();
      chartStateRef.current = {
        chart: null,
        candlestickSeries: null,
        volumeSeries: null,
        lineSeries: new Map(),
        priceLines: new Map(),
        oscillators: new Map(),
        markersPlugin: null,
      };
      setIsReady(false);
    };
  }, [containerRef]); // Solo containerRef como dependencia

  // Actualizar tema sin recrear el chart
  useEffect(() => {
    const { chart, candlestickSeries } = chartStateRef.current;
    if (!chart || !candlestickSeries) return;

    chart.applyOptions({
      layout: {
        background: { type: ColorType.Solid, color: theme.background },
        textColor: theme.text,
      },
      grid: {
        vertLines: { color: theme.grid },
        horzLines: { color: theme.grid },
      },
      crosshair: {
        vertLine: {
          color: theme.crosshair,
          labelBackgroundColor: theme.crosshair,
        },
        horzLine: {
          color: theme.crosshair,
          labelBackgroundColor: theme.crosshair,
        },
      },
    });

    candlestickSeries.applyOptions({
      upColor: theme.upColor,
      downColor: theme.downColor,
      borderUpColor: theme.borderUp,
      borderDownColor: theme.borderDown,
      wickUpColor: theme.wickUp,
      wickDownColor: theme.wickDown,
    });
  }, [theme]);

  // Actualizar formatter de tiempo cuando cambie el timezone
  useEffect(() => {
    const { chart } = chartStateRef.current;
    if (!chart) return;

    chart.applyOptions({
      timeScale: {
        tickMarkFormatter: (time: Time) => {
          return formatChartTime(time as number, timezone);
        },
      },
    });
  }, [timezone]);

  // Establecer datos de velas
  const setCandleData = useCallback((data: CandleData[]) => {
    const { candlestickSeries } = chartStateRef.current;
    if (!candlestickSeries) return;
    candlestickSeries.setData(data as CandlestickData[]);
  }, []);

  // Establecer datos de volumen
  const setVolumeData = useCallback((data: VolumeData[]) => {
    const { volumeSeries } = chartStateRef.current;
    if (!volumeSeries) return;
    volumeSeries.setData(data as HistogramData[]);
  }, []);

  // Añadir/actualizar línea (para indicadores overlay como EMA)
  const setLineData = useCallback((id: string, data: TimeSeriesData[], color: string, lineWidth: number = 2) => {
    const { chart, lineSeries } = chartStateRef.current;
    if (!chart) return;

    let series = lineSeries.get(id);
    if (!series) {
      series = chart.addSeries(LineSeries, {
        color,
        lineWidth: lineWidth as 1 | 2 | 3 | 4,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      lineSeries.set(id, series);
    } else {
      series.applyOptions({ color, lineWidth: lineWidth as 1 | 2 | 3 | 4 });
    }

    series.setData(data as LineData[]);
  }, []);

  // Eliminar línea de indicador
  const removeLine = useCallback((id: string) => {
    const { chart, lineSeries } = chartStateRef.current;
    if (!chart) return;

    const series = lineSeries.get(id);
    if (series) {
      chart.removeSeries(series);
      lineSeries.delete(id);
    }
  }, []);

  // Añadir/actualizar línea de probabilidad (0-100% en escala izquierda)
  const setProbabilityData = useCallback((id: string, data: TimeSeriesData[], color: string, lineWidth: number = 2) => {
    const { chart, lineSeries } = chartStateRef.current;
    if (!chart) return;

    // Ensure left price scale is configured for 0-100%
    chart.priceScale('left').applyOptions({
      visible: true,
      scaleMargins: { top: 0.1, bottom: 0.1 },
      borderVisible: true,
    });

    let series = lineSeries.get(id);
    if (!series) {
      series = chart.addSeries(LineSeries, {
        color,
        lineWidth: lineWidth as 1 | 2 | 3 | 4,
        priceLineVisible: false,
        lastValueVisible: true,
        priceScaleId: 'left',
        priceFormat: {
          type: 'custom',
          formatter: (price: number) => `${price.toFixed(0)}%`,
        },
      });
      lineSeries.set(id, series);
    } else {
      series.applyOptions({ color, lineWidth: lineWidth as 1 | 2 | 3 | 4 });
    }

    series.setData(data as LineData[]);
  }, []);

  // Añadir línea de precio horizontal (para anotaciones)
  const addPriceLine = useCallback((id: string, price: number, color: string, lineWidth: number = 1, lineStyle: number = 0, title?: string) => {
    const { candlestickSeries, priceLines } = chartStateRef.current;
    if (!candlestickSeries) return;

    // Eliminar línea existente si hay
    const existing = priceLines.get(id);
    if (existing) {
      candlestickSeries.removePriceLine(existing);
    }

    const priceLine = candlestickSeries.createPriceLine({
      price,
      color,
      lineWidth: lineWidth as 1 | 2 | 3 | 4,
      lineStyle,
      axisLabelVisible: true,
      title: title || '',
    });

    priceLines.set(id, priceLine);
  }, []);

  // Eliminar línea de precio
  const removePriceLine = useCallback((id: string) => {
    const { candlestickSeries, priceLines } = chartStateRef.current;
    if (!candlestickSeries) return;

    const priceLine = priceLines.get(id);
    if (priceLine) {
      candlestickSeries.removePriceLine(priceLine);
      priceLines.delete(id);
    }
  }, []);

  // Limpiar todas las líneas de precio
  const clearAllPriceLines = useCallback(() => {
    const { candlestickSeries, priceLines } = chartStateRef.current;
    if (!candlestickSeries) return;

    priceLines.forEach((line) => {
      candlestickSeries.removePriceLine(line);
    });
    priceLines.clear();
  }, []);

  // Ajustar vista a todos los datos
  const fitContent = useCallback(() => {
    const { chart } = chartStateRef.current;
    if (!chart) return;
    chart.timeScale().fitContent();
  }, []);

  // Scroll al rango específico
  const setVisibleRange = useCallback((from: Time, to: Time) => {
    const { chart } = chartStateRef.current;
    if (!chart) return;
    chart.timeScale().setVisibleRange({ from, to });
  }, []);

  // Establecer rango visible usando índices lógicos (para sincronización entre charts)
  const setVisibleLogicalRange = useCallback((range: LogicalRange) => {
    const { chart } = chartStateRef.current;
    if (!chart) return;
    chart.timeScale().setVisibleLogicalRange({
      from: range.from,
      to: range.to,
    });
  }, []);

  // Obtener rango visible
  const getVisibleRange = useCallback(() => {
    const { chart } = chartStateRef.current;
    if (!chart) return null;
    return chart.timeScale().getVisibleRange();
  }, []);

  // Zoom in/out
  const zoomIn = useCallback(() => {
    const { chart } = chartStateRef.current;
    if (!chart) return;
    const range = chart.timeScale().getVisibleRange();
    if (!range) return;
    const diff = (range.to as number) - (range.from as number);
    const center = ((range.from as number) + (range.to as number)) / 2;
    const newDiff = diff * 0.75;
    chart.timeScale().setVisibleRange({
      from: (center - newDiff / 2) as Time,
      to: (center + newDiff / 2) as Time,
    });
  }, []);

  const zoomOut = useCallback(() => {
    const { chart } = chartStateRef.current;
    if (!chart) return;
    const range = chart.timeScale().getVisibleRange();
    if (!range) return;
    const diff = (range.to as number) - (range.from as number);
    const center = ((range.from as number) + (range.to as number)) / 2;
    const newDiff = diff * 1.33;
    chart.timeScale().setVisibleRange({
      from: (center - newDiff / 2) as Time,
      to: (center + newDiff / 2) as Time,
    });
  }, []);

  // Obtener chart API para usos avanzados
  const getChartApi = useCallback(() => chartStateRef.current.chart, []);

  // Establecer marcadores en el chart (API v5 usa createSeriesMarkers)
  const setMarkers = useCallback((markers: ChartMarker[]) => {
    const { candlestickSeries } = chartStateRef.current;
    if (!candlestickSeries) return;

    const seriesMarkers: SeriesMarker<Time>[] = markers.map((m) => ({
      time: m.time,
      position: m.position,
      shape: m.shape,
      color: m.color,
      text: m.text || '',
      size: m.size || 1,
    }));

    // Si ya existe un plugin de marcadores, actualizarlo; si no, crear uno nuevo
    if (chartStateRef.current.markersPlugin) {
      chartStateRef.current.markersPlugin.setMarkers(seriesMarkers);
    } else {
      chartStateRef.current.markersPlugin = createSeriesMarkers(candlestickSeries, seriesMarkers);
    }
  }, []);

  // Limpiar todos los marcadores
  const clearMarkers = useCallback(() => {
    if (chartStateRef.current.markersPlugin) {
      chartStateRef.current.markersPlugin.setMarkers([]);
    }
  }, []);

  // Convertir coordenadas de pantalla a tiempo y precio
  const coordinatesToPriceAndTime = useCallback((x: number, y: number) => {
    const { chart, candlestickSeries } = chartStateRef.current;
    if (!chart || !candlestickSeries) return null;

    const price = candlestickSeries.coordinateToPrice(y);
    if (price === null) return null;

    // Intentar obtener tiempo directo
    let time = chart.timeScale().coordinateToTime(x);

    // Si está fuera del rango, extrapolar el tiempo
    if (time === null) {
      const logicalIndex = chart.timeScale().coordinateToLogical(x);
      if (logicalIndex === null) return null;

      const data = candlestickSeries.data();
      if (!data || data.length < 2) return null;

      const firstTime = data[0].time as number;
      const lastTime = data[data.length - 1].time as number;
      const interval = (lastTime - firstTime) / (data.length - 1);
      time = (firstTime + logicalIndex * interval) as Time;
    }

    return { time, price };
  }, []);

  // Convertir tiempo a coordenada X
  const timeToCoordinate = useCallback((time: Time): number | null => {
    const { chart, candlestickSeries } = chartStateRef.current;
    if (!chart || !candlestickSeries) return null;

    // Intentar obtener coordenada directa
    const coordinate = chart.timeScale().timeToCoordinate(time);
    if (coordinate !== null) return coordinate;

    // Si el tiempo está fuera del rango, calcular la coordenada basándose en el índice lógico
    const data = candlestickSeries.data();
    if (!data || data.length < 2) return null;

    const firstTime = data[0].time as number;
    const lastTime = data[data.length - 1].time as number;
    const interval = (lastTime - firstTime) / (data.length - 1);
    const logicalIndex = ((time as number) - firstTime) / interval;

    return chart.timeScale().logicalToCoordinate(logicalIndex as unknown as Logical);
  }, []);

  // Obtener el espaciado entre barras (ancho de una vela)
  const getBarSpacing = useCallback((): number => {
    const { chart } = chartStateRef.current;
    if (!chart) return 6; // default
    return chart.timeScale().options().barSpacing;
  }, []);

  // Obtener dimensiones del chart
  const getChartDimensions = useCallback((): { width: number; height: number } | null => {
    const { chart } = chartStateRef.current;
    if (!chart) return null;
    const container = containerRef.current;
    if (!container) return null;
    return { width: container.clientWidth, height: container.clientHeight };
  }, []);

  // Convertir precio a coordenada Y
  const priceToCoordinate = useCallback((price: number): number | null => {
    const { candlestickSeries } = chartStateRef.current;
    if (!candlestickSeries) return null;
    return candlestickSeries.priceToCoordinate(price);
  }, []);

  // Actualizar márgenes de escala cuando hay osciladores
  const updateScaleMargins = useCallback(() => {
    const { chart, oscillators } = chartStateRef.current;
    if (!chart) return;

    const oscillatorCount = oscillators.size;
    if (oscillatorCount === 0) {
      // Sin osciladores: velas ocupan todo
      chart.priceScale('right').applyOptions({
        scaleMargins: { top: 0.02, bottom: 0.02 },
      });
      return;
    }

    // Con osciladores: cada uno ocupa ~18% del chart en la parte inferior
    const oscillatorHeight = 0.18;
    const totalOscillatorSpace = oscillatorCount * oscillatorHeight;

    // Velas: dejar espacio en la parte inferior para osciladores
    chart.priceScale('right').applyOptions({
      scaleMargins: { top: 0.02, bottom: totalOscillatorSpace + 0.02 },
    });

    // Posicionar cada oscilador en la parte inferior
    const oscKeys = Array.from(oscillators.keys());
    oscKeys.forEach((key, index) => {
      // El primer oscilador va en la parte más baja
      const bottomOffset = index * oscillatorHeight;
      const top = 1 - totalOscillatorSpace + bottomOffset;
      const bottom = (oscillatorCount - index - 1) * oscillatorHeight;

      chart.priceScale(key).applyOptions({
        scaleMargins: { top: top + 0.01, bottom: bottom + 0.01 },
      });
    });
  }, []);

  // Establecer datos del RSI (integrado en el mismo chart)
  const setRSIData = useCallback((
    data: TimeSeriesData[],
    color: string,
    overbought: number = 70,
    oversold: number = 30,
    sellThreshold?: number
  ) => {
    const { chart, oscillators } = chartStateRef.current;
    if (!chart || data.length === 0) return;

    const priceScaleId = 'rsi';
    let pane = oscillators.get(priceScaleId);

    // Crear series si no existen
    if (!pane) {
      // Línea de sobrecompra
      const overboughtLine = chart.addSeries(LineSeries, {
        color: 'rgba(239, 83, 80, 0.5)',
        lineWidth: 1,
        lineStyle: 2,
        priceLineVisible: false,
        lastValueVisible: false,
        priceScaleId,
      });

      // Línea de sobreventa
      const oversoldLine = chart.addSeries(LineSeries, {
        color: 'rgba(38, 166, 154, 0.5)',
        lineWidth: 1,
        lineStyle: 2,
        priceLineVisible: false,
        lastValueVisible: false,
        priceScaleId,
      });

      // Línea de sell threshold
      const sellThresholdLine = chart.addSeries(LineSeries, {
        color: 'rgba(255, 152, 0, 0.7)',
        lineWidth: 1,
        lineStyle: 3,
        priceLineVisible: false,
        lastValueVisible: false,
        priceScaleId,
      });

      // Serie RSI principal
      const rsiSeries = chart.addSeries(LineSeries, {
        color,
        lineWidth: 2,
        priceLineVisible: false,
        lastValueVisible: true,
        priceScaleId,
      });

      pane = {
        series: [rsiSeries],
        refLines: [overboughtLine, oversoldLine, sellThresholdLine],
      };
      oscillators.set(priceScaleId, pane);

      // Configurar escala del RSI
      chart.priceScale(priceScaleId).applyOptions({
        autoScale: true,
        borderVisible: false,
      });

      updateScaleMargins();
    }

    // Actualizar datos
    const times = data.map(d => d.time);
    const [rsiSeries] = pane.series;
    const [overboughtLine, oversoldLine, sellThresholdLine] = pane.refLines;

    rsiSeries.setData(data as LineData[]);
    rsiSeries.applyOptions({ color });

    overboughtLine.setData(times.map(t => ({ time: t, value: overbought })) as LineData[]);
    oversoldLine.setData(times.map(t => ({ time: t, value: oversold })) as LineData[]);

    if (sellThreshold && sellThreshold > 0) {
      sellThresholdLine.setData(times.map(t => ({ time: t, value: sellThreshold })) as LineData[]);
    } else {
      sellThresholdLine.setData([]);
    }
  }, [updateScaleMargins]);

  // Eliminar RSI del chart
  const removeRSI = useCallback(() => {
    const { chart, oscillators } = chartStateRef.current;
    if (!chart) return;

    const pane = oscillators.get('rsi');
    if (pane) {
      pane.series.forEach(s => chart.removeSeries(s));
      pane.refLines.forEach(s => chart.removeSeries(s));
      oscillators.delete('rsi');
      updateScaleMargins();
    }
  }, [updateScaleMargins]);

  // Establecer datos de un oscilador generico (Stochastic, Williams %R, etc.)
  // Soporta multiples lineas de datos (ej: Stochastic K y D)
  const setOscillatorData = useCallback((
    id: string,
    data: Array<{ data: TimeSeriesData[]; color: string; lineWidth?: number }>,
    options?: {
      upperLine?: number;
      lowerLine?: number;
      upperLineColor?: string;
      lowerLineColor?: string;
    }
  ) => {
    const { chart, oscillators } = chartStateRef.current;
    if (!chart || data.length === 0 || data[0].data.length === 0) return;

    const priceScaleId = `osc-${id}`;
    let pane = oscillators.get(priceScaleId);

    // Crear series si no existen
    if (!pane) {
      const refLines: ISeriesApi<'Line'>[] = [];

      // Linea superior (ej: overbought)
      if (options?.upperLine !== undefined) {
        const upperRefLine = chart.addSeries(LineSeries, {
          color: options.upperLineColor || 'rgba(239, 83, 80, 0.5)',
          lineWidth: 1,
          lineStyle: 2,
          priceLineVisible: false,
          lastValueVisible: false,
          priceScaleId,
        });
        refLines.push(upperRefLine);
      }

      // Linea inferior (ej: oversold)
      if (options?.lowerLine !== undefined) {
        const lowerRefLine = chart.addSeries(LineSeries, {
          color: options.lowerLineColor || 'rgba(38, 166, 154, 0.5)',
          lineWidth: 1,
          lineStyle: 2,
          priceLineVisible: false,
          lastValueVisible: false,
          priceScaleId,
        });
        refLines.push(lowerRefLine);
      }

      // Crear series para cada linea de datos
      const series: ISeriesApi<'Line'>[] = [];
      for (let i = 0; i < data.length; i++) {
        const lineConfig = data[i];
        const lineSeries = chart.addSeries(LineSeries, {
          color: lineConfig.color,
          lineWidth: (lineConfig.lineWidth ?? 2) as 1 | 2 | 3 | 4,
          priceLineVisible: false,
          lastValueVisible: i === 0, // Solo la primera linea muestra el ultimo valor
          priceScaleId,
        });
        series.push(lineSeries);
      }

      pane = {
        series,
        refLines,
      };
      oscillators.set(priceScaleId, pane);

      // Configurar escala del oscilador
      chart.priceScale(priceScaleId).applyOptions({
        autoScale: true,
        borderVisible: false,
      });

      updateScaleMargins();
    }

    // Actualizar datos
    const times = data[0].data.map(d => d.time);

    // Actualizar cada serie de datos
    for (let i = 0; i < Math.min(data.length, pane.series.length); i++) {
      pane.series[i].setData(data[i].data as LineData[]);
      pane.series[i].applyOptions({ color: data[i].color, lineWidth: (data[i].lineWidth ?? 2) as 1 | 2 | 3 | 4 });
    }

    // Actualizar lineas de referencia
    if (pane.refLines.length > 0 && options?.upperLine !== undefined) {
      pane.refLines[0].setData(times.map(t => ({ time: t, value: options.upperLine! })) as LineData[]);
    }
    if (pane.refLines.length > 1 && options?.lowerLine !== undefined) {
      pane.refLines[1].setData(times.map(t => ({ time: t, value: options.lowerLine! })) as LineData[]);
    }
  }, [updateScaleMargins]);

  // Eliminar un oscilador generico del chart
  const removeOscillator = useCallback((id: string) => {
    const { chart, oscillators } = chartStateRef.current;
    if (!chart) return;

    const priceScaleId = `osc-${id}`;
    const pane = oscillators.get(priceScaleId);
    if (pane) {
      pane.series.forEach(s => chart.removeSeries(s));
      pane.refLines.forEach(s => chart.removeSeries(s));
      oscillators.delete(priceScaleId);
      updateScaleMargins();
    }
  }, [updateScaleMargins]);

  return {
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
    coordinatesToPriceAndTime,
    timeToCoordinate,
    priceToCoordinate,
    getBarSpacing,
    getChartDimensions,
    fitContent,
    setVisibleRange,
    setVisibleLogicalRange,
    getVisibleRange,
    zoomIn,
    zoomOut,
    getChartApi,
    // Osciladores integrados
    setRSIData,
    removeRSI,
    setOscillatorData,
    removeOscillator,
  };
}
