import { useRef, useEffect, useCallback, useState, useMemo, forwardRef, useImperativeHandle } from 'react';
import { v4 as uuidv4 } from 'uuid';
import type { Time } from 'lightweight-charts';
import { CandlestickChart, type CandlestickChartRef, type OHLCVCrosshairData, type LogicalRange } from '../CandlestickChart';
import { MACDPanel } from '../IndicatorPanels';
import { AnnotationToolbar, AnnotationEditor, AnnotationsList } from '../Annotations';
import { ChartToolbar, IndicatorConfigModal, ActiveIndicatorsList } from '../Controls';
import { useChartData, useIndicators, useMLIndicators, useAnnotations } from '../../hooks';
import { exportOHLCVWithMarkersAsCSV } from '../../services/persistenceService';
import { useTrades, TradeOverlay, convertBacktestTradesToTrades, convertTradesToAnnotations, type BacktestTrade } from '../../integrations/tradloop';
import type {
  Theme,
  ThemeColors,
  IndicatorConfig,
  IndicatorType,
  ChartConfig,
  IndicatorResult,
  MACDResult,
  BollingerResult,
  ADXResult,
  KeltnerChannelsResult,
  DonchianChannelsResult,
  ParabolicSARResult,
  SupertrendResult,
  IchimokuResult,
  PivotPointsResult,
  StochasticResult,
  TimeSeriesData,
  OHLCVData,
  LineAnnotation,
  MarkerAnnotation,
  TextAnnotation,
} from '../../types';
import { DARK_THEME, LIGHT_THEME, ENTRY_MARKER_STYLE, EXIT_MARKER_STYLE } from '../../types';
import styles from './TradingChart.module.css';

// Interfaz para exponer métodos del TradingChart
export interface TradingChartRef {
  navigateToTime: (timestamp: number) => void;
  navigateToTrade: (entryTimestamp: number, exitTimestamp: number) => void;
}

interface TradingChartProps {
  /** Datos para mostrar en el gráfico (sin warmup) */
  initialData?: OHLCVData[];
  /** Datos completos incluyendo warmup para cálculo de indicadores */
  indicatorData?: OHLCVData[];
  /** Número de velas de warmup al inicio de indicatorData */
  warmupCount?: number;
  initialConfig?: Partial<ChartConfig>;
  onConfigChange?: (config: ChartConfig) => void;
  className?: string;
  /** Trades de backtest para visualizar automaticamente en el grafico */
  backtestTrades?: BacktestTrade[];
  /** ID del trade seleccionado para resaltar en el grafico */
  selectedTradeId?: number | null;
  /** Train/Test split para mostrar overlay (0-100, null = no mostrar) */
  trainTestSplit?: number | null;
}

export const TradingChart = forwardRef<TradingChartRef, TradingChartProps>(function TradingChart({
  initialData,
  indicatorData: indicatorDataProp,
  warmupCount = 0,
  initialConfig,
  onConfigChange,
  className,
  backtestTrades,
  selectedTradeId,
  trainTestSplit,
}, ref) {
  const chartRef = useRef<CandlestickChartRef>(null);
  const dataLoadedRef = useRef(false);
  const isUpdatingPreviewRef = useRef(false);
  // Ref para evitar loops infinitos de sincronización entre charts
  const isMainChartRangeChangeRef = useRef(false);
  // Ref para evitar actualizaciones de estado durante la carga de datos
  const isLoadingDataRef = useRef(false);

  const [theme, setTheme] = useState<Theme>(initialConfig?.theme || 'dark');
  const [symbol, setSymbol] = useState(initialConfig?.symbol || '');
  const [indicators, setIndicators] = useState<IndicatorConfig[]>(initialConfig?.indicators || []);
  const [crosshairData, setCrosshairData] = useState<OHLCVCrosshairData | null>(null);
  const crosshairDataRef = useRef<OHLCVCrosshairData | null>(null); // Ref para evitar re-renders en calculos
  const [visibleLogicalRange, setVisibleLogicalRange] = useState<LogicalRange | null>(null);
  // Time range para sincronizar con paneles de indicadores (basado en tiempo, no índices)
  const [visibleTimeRange, setVisibleTimeRange] = useState<{ from: Time; to: Time } | null>(null);

  // Estado de drag para anotaciones
  type DragType =
    | 'vertical' | 'horizontal'
    | 'diagonal-body' | 'diagonal-start' | 'diagonal-end'
    | 'rect-body' | 'rect-tl' | 'rect-tr' | 'rect-bl' | 'rect-br';

  interface DragState {
    isDragging: boolean;
    draggedId: string | null;
    dragType: DragType | null;
    initialPoint: { time: Time; price: number } | null;
    // Para líneas de tendencia y rectángulos, guardar el delta entre puntos
    startToEndDelta?: { timeDelta: number; priceDelta: number };
  }

  const [dragState, setDragState] = useState<DragState>({
    isDragging: false,
    draggedId: null,
    dragType: null,
    initialPoint: null,
  });

  // Modal de indicadores
  const [modalOpen, setModalOpen] = useState(false);
  const [modalIndicatorType, setModalIndicatorType] = useState<IndicatorType | null>(null);
  const [editingIndicator, setEditingIndicator] = useState<IndicatorConfig | null>(null);

  // Editor de anotaciones
  const [showAnnotationEditor, setShowAnnotationEditor] = useState(false);

  const themeColors: ThemeColors = theme === 'dark' ? DARK_THEME : LIGHT_THEME;

  const { data, candleData, volumeData, hasVolume, hasSignal, isLoading, error, loadCSV, setData } = useChartData(themeColors);

  // Usar datos completos (con warmup) para cálculo de indicadores si están disponibles
  const indicatorSourceData = indicatorDataProp && indicatorDataProp.length > 0 ? indicatorDataProp : data;
  const rawCalculatedIndicators = useIndicators(indicatorSourceData, indicators);

  // Si hay warmup, recortar los resultados de indicadores para alinear con los datos de display
  const calculatedIndicators = useMemo(() => {
    if (warmupCount === 0 || !indicatorDataProp || indicatorDataProp.length === 0) {
      return rawCalculatedIndicators;
    }
    // Recortar el inicio de cada indicador para quitar las velas de warmup
    return rawCalculatedIndicators.map((ind) => ({
      ...ind,
      data: ind.data.slice(warmupCount),
    }));
  }, [rawCalculatedIndicators, warmupCount, indicatorDataProp]);

  // ML probability indicators (async from backend)
  const { mlIndicators, loading: mlLoading } = useMLIndicators(indicatorSourceData, indicators);

  // Si hay warmup, recortar los resultados de indicadores ML
  const processedMLIndicators = useMemo(() => {
    if (warmupCount === 0 || !indicatorDataProp || indicatorDataProp.length === 0 || mlIndicators.length === 0) {
      return mlIndicators;
    }
    return mlIndicators.map((ind) => ({
      ...ind,
      data: ind.data.slice(warmupCount),
    }));
  }, [mlIndicators, warmupCount, indicatorDataProp]);

  // Exponer métodos del componente a través del ref
  useImperativeHandle(ref, () => ({
    navigateToTime: (timestamp: number) => {
      if (!chartRef.current) return;

      // Detectar el timeframe del chart
      let timeframeSeconds = 3600; // Default: 1 hora
      if (candleData.length >= 2) {
        const t1 = candleData[0].time as number;
        const t2 = candleData[1].time as number;
        timeframeSeconds = Math.abs(t2 - t1);
      }

      // Mostrar aproximadamente 50 velas alrededor del punto
      const rangeHalf = 25 * timeframeSeconds;
      const from = (timestamp - rangeHalf) as Time;
      const to = (timestamp + rangeHalf) as Time;
      chartRef.current.setVisibleRange(from, to);
    },
    navigateToTrade: (entryTimestamp: number, exitTimestamp: number) => {
      console.log('[TradingChart] navigateToTrade called:', { entryTimestamp, exitTimestamp });
      if (!chartRef.current) {
        console.warn('[TradingChart] chartRef.current is null!');
        return;
      }

      // Detectar el timeframe del chart (diferencia entre velas consecutivas)
      let timeframeSeconds = 3600; // Default: 1 hora
      if (candleData.length >= 2) {
        const t1 = candleData[0].time as number;
        const t2 = candleData[1].time as number;
        timeframeSeconds = Math.abs(t2 - t1);
      }

      // Número mínimo de velas a mostrar para buena resolución visual
      const MIN_VISIBLE_CANDLES = 80;

      // Calcular la duración del trade
      const duration = exitTimestamp - entryTimestamp;

      // Rango mínimo basado en número de velas (se adapta al timeframe)
      const minRangeSeconds = MIN_VISIBLE_CANDLES * timeframeSeconds;

      // Calcular rango ideal con padding generoso (2.5x = 75% cada lado)
      const idealRange = duration * 2.5;

      // Usar el mayor entre el rango ideal y el mínimo de velas
      const totalRange = Math.max(idealRange, minRangeSeconds);

      // Centrar el trade en el rango visible
      const center = (entryTimestamp + exitTimestamp) / 2;
      const from = (center - totalRange / 2) as Time;
      const to = (center + totalRange / 2) as Time;

      chartRef.current.setVisibleRange(from, to);
    },
  }), [candleData]);

  // ============ VIRTUALIZACION: Windowing de velas ============
  // Constantes de configuracion
  const WINDOW_SIZE = 5000;  // Total de velas en ventana (aumentado para mejor cobertura)
  const WINDOW_PADDING = 1000; // Velas extra antes/despues del area visible
  const MIN_DATA_FOR_WINDOWING = 20000; // Minimo de velas para activar windowing (browsers modernos manejan bien hasta ~15-20k)

  // Estados para windowing
  const [dataOffset, setDataOffset] = useState(0);
  const prevDataOffsetRef = useRef(0);
  const windowUpdatePendingRef = useRef(false);
  const pendingRangeRef = useRef<LogicalRange | null>(null);

  // Determinar si se debe usar windowing
  const useWindowing = candleData.length > MIN_DATA_FOR_WINDOWING;

  // Asegurar que candleData esta ordenado por tiempo y sin duplicados
  const sortedCandleData = useMemo(() => {
    if (candleData.length <= 1) return candleData;

    // Verificar si ya esta ordenado y sin duplicados
    let needsProcessing = false;
    for (let i = 1; i < candleData.length; i++) {
      if ((candleData[i].time as number) <= (candleData[i - 1].time as number)) {
        needsProcessing = true;
        break;
      }
    }

    if (!needsProcessing) return candleData;

    // Ordenar y eliminar duplicados (mantener el ultimo valor para cada timestamp)
    console.warn('CandleData needs sorting/deduplication...');
    const sorted = [...candleData].sort((a, b) => (a.time as number) - (b.time as number));

    // Deduplicar manteniendo el ultimo valor para cada timestamp
    const deduped: typeof candleData = [];
    for (let i = 0; i < sorted.length; i++) {
      const current = sorted[i];
      const next = sorted[i + 1];
      // Solo agregar si es el ultimo con este timestamp
      if (!next || (current.time as number) !== (next.time as number)) {
        deduped.push(current);
      }
    }

    return deduped;
  }, [candleData]);

  // Calcular datos de ventana - usando solo dataOffset para evitar inconsistencias
  const windowedCandleData = useMemo(() => {
    if (!useWindowing) return sortedCandleData;

    // Usar dataOffset para determinar la ventana
    const windowStart = dataOffset;
    const windowEnd = Math.min(sortedCandleData.length, dataOffset + WINDOW_SIZE);

    return sortedCandleData.slice(windowStart, windowEnd);
  }, [sortedCandleData, dataOffset, useWindowing]);

  // Calcular volume data para la ventana - usando mismo offset que candles
  const windowedVolumeData = useMemo(() => {
    if (!useWindowing || !hasVolume) return volumeData;

    const windowStart = dataOffset;
    const windowEnd = Math.min(volumeData.length, dataOffset + WINDOW_SIZE);
    // Nota: volumeData deberia tener el mismo orden que candleData

    return volumeData.slice(windowStart, windowEnd);
  }, [volumeData, hasVolume, dataOffset, useWindowing]);

  // Actualizar offset cuando el usuario navega cerca del borde de la ventana
  const updateWindowOffset = useCallback((range: LogicalRange) => {
    if (!useWindowing || windowUpdatePendingRef.current) return;
    if (sortedCandleData.length === 0) return;

    // range.from y range.to son indices relativos a windowedCandleData (0-indexed)
    // Convertir a indices absolutos sumando dataOffset
    const absoluteFrom = Math.floor(range.from) + dataOffset;
    const absoluteTo = Math.ceil(range.to) + dataOffset;

    // Calcular el centro visible en coordenadas absolutas
    const absoluteCenter = Math.floor((absoluteFrom + absoluteTo) / 2);

    // Verificar si el usuario esta viendo fuera de la ventana actual
    // o cerca de los bordes
    const windowEnd = dataOffset + WINDOW_SIZE;
    const isNearStart = absoluteFrom < dataOffset + WINDOW_PADDING;
    const isNearEnd = absoluteTo > windowEnd - WINDOW_PADDING;
    const isOutsideWindow = absoluteFrom < dataOffset || absoluteTo > windowEnd;

    if (isOutsideWindow || isNearStart || isNearEnd) {
      // Calcular nueva ventana centrada en el area visible
      // con padding extra para permitir scroll suave
      const idealWindowStart = Math.max(0, Math.min(
        sortedCandleData.length - WINDOW_SIZE,
        absoluteCenter - Math.floor(WINDOW_SIZE / 2)
      ));

      // Solo actualizar si el cambio es significativo (evitar micro-updates)
      const offsetDiff = Math.abs(idealWindowStart - dataOffset);
      if (offsetDiff > 50) {
        windowUpdatePendingRef.current = true;

        // Calcular el nuevo rango visible ANTES de cambiar el offset
        const visibleCount = range.to - range.from;
        const newRangeFrom = absoluteFrom - idealWindowStart;
        const newRangeTo = newRangeFrom + visibleCount;

        // Guardar el nuevo rango para aplicarlo después del cambio de datos
        pendingRangeRef.current = { from: newRangeFrom, to: newRangeTo };

        setDataOffset(idealWindowStart);

        // Usar setTimeout para permitir que React actualice el chart
        setTimeout(() => {
          windowUpdatePendingRef.current = false;
        }, 100);
      }
    }
  }, [useWindowing, dataOffset, sortedCandleData.length]);

  // ============ FILTRADO DE ANOTACIONES POR VENTANA ============
  // Filtrar anotaciones para solo renderizar las que estan en la ventana visible
  const visibleAnnotations = useMemo(() => {
    // Si no hay visibleLogicalRange o pocos datos, mostrar todas las anotaciones
    if (!visibleLogicalRange || sortedCandleData.length === 0) {
      return null; // null significa "usar annotations original"
    }

    // Obtener timestamps de la ventana visible actual
    // Usamos un padding extra para evitar que las lineas desaparezcan abruptamente
    const ANNOTATION_PADDING = 50; // velas extra a cada lado
    const startIndex = Math.max(0, Math.floor(visibleLogicalRange.from) - ANNOTATION_PADDING + dataOffset);
    const endIndex = Math.min(sortedCandleData.length - 1, Math.ceil(visibleLogicalRange.to) + ANNOTATION_PADDING + dataOffset);

    const windowStartTime = sortedCandleData[startIndex]?.time as number;
    const windowEndTime = sortedCandleData[endIndex]?.time as number;

    if (!windowStartTime || !windowEndTime) {
      return null;
    }

    return {
      windowStartTime,
      windowEndTime,
    };
  }, [visibleLogicalRange, sortedCandleData, dataOffset]);

  // Extraer valores primitivos para evitar re-renders innecesarios
  const windowStartTime = visibleAnnotations?.windowStartTime ?? null;
  const windowEndTime = visibleAnnotations?.windowEndTime ?? null;

  // Funcion helper para verificar si una anotacion esta en la ventana
  const isInWindow = useCallback((startTime: number, endTime?: number): boolean => {
    if (windowStartTime === null || windowEndTime === null) return true; // Sin filtro, mostrar todo

    const end = endTime || startTime;

    // Incluir si alguna parte de la anotacion esta en la ventana
    return !(end < windowStartTime || startTime > windowEndTime);
  }, [windowStartTime, windowEndTime]);
  // ============ FIN FILTRADO DE ANOTACIONES ============

  const {
    annotations,
    activeTool,
    selectedIds,
    pendingPoint,
    setActiveTool,
    addLine,
    updateLine,
    addMarker,
    addTradeMarker,
    updateMarker,
    addRectangle,
    updateRectangle,
    addText,
    updateText,
    selectAnnotation,
    toggleSelection,
    removeSelected,
    removeAnnotation,
    setPendingPoint,
    clearAll: clearAnnotations,
    setAnnotations,
  } = useAnnotations(initialConfig?.annotations);

  // Ref para acceder a las anotaciones sin causar re-renders
  // Declarado aquí para poder usarlo en los useEffects de combinación de trades
  const annotationsRef = useRef(annotations);
  annotationsRef.current = annotations;

  // Trade overlay state
  const [showTradeOverlay, setShowTradeOverlay] = useState(false);

  // Detectar IP del servidor - usa la misma IP desde donde se carga el frontend
  const apiBaseUrl = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1'
    ? 'http://localhost:8000'
    : `http://${window.location.hostname}:8000`;

  const {
    trades,
    isLoading: tradesLoading,
    error: tradesError,
    performance,
    displayOptions: tradeDisplayOptions,
    strategies,
    selectedStrategy,
    tradeAnnotations,
    stats: tradeStats,
    fetchStrategies,
    fetchTrades,
    fetchPerformance,
    setDisplayOptions: setTradeDisplayOptions,
    clearTrades,
  } = useTrades({ apiBaseUrl, autoFetchStrategies: false });

  // Combinar anotaciones de trades con anotaciones manuales
  useEffect(() => {
    if (trades.length > 0 && tradeAnnotations.lines.length > 0) {
      // Usar annotationsRef para obtener el valor más reciente sin causar dependencias circulares
      const current = annotationsRef.current;
      setAnnotations({
        lines: [
          ...current.lines.filter((l) => !l.id.startsWith('trade-')),
          ...tradeAnnotations.lines,
        ],
        markers: current.markers,
        rectangles: [
          ...current.rectangles.filter((r) => !r.id.startsWith('trade-')),
          ...tradeAnnotations.rectangles,
        ],
        texts: [
          ...current.texts.filter((t) => !t.id.startsWith('trade-')),
          ...tradeAnnotations.texts,
        ],
      });
    }
  }, [trades.length, tradeAnnotations, setAnnotations]);

  // Mostrar trades de backtest automaticamente cuando se reciben
  useEffect(() => {
    console.log('[TradingChart] backtestTrades received:', backtestTrades?.length || 0);
    if (!backtestTrades || backtestTrades.length === 0) return;

    // Convertir BacktestTrade[] a Trade[] y luego a anotaciones
    const convertedTrades = convertBacktestTradesToTrades(backtestTrades);
    console.log('[TradingChart] convertedTrades:', convertedTrades.length);
    const backtestAnnotations = convertTradesToAnnotations(convertedTrades, {
      showConnectingLines: true,
      showLabels: backtestTrades.length <= 20,
      highlightProfitable: backtestTrades.length <= 30,
    });
    console.log('[TradingChart] backtestAnnotations:', {
      lines: backtestAnnotations.lines.length,
      rectangles: backtestAnnotations.rectangles.length,
      texts: backtestAnnotations.texts.length,
    });

    // Usar annotationsRef para obtener el valor más reciente sin causar dependencias circulares
    const current = annotationsRef.current;
    const newAnnotations = {
      lines: [
        ...current.lines.filter((l) => !l.id.startsWith('trade-')),
        ...backtestAnnotations.lines,
      ],
      markers: current.markers,
      rectangles: [
        ...current.rectangles.filter((r) => !r.id.startsWith('trade-')),
        ...backtestAnnotations.rectangles,
      ],
      texts: [
        ...current.texts.filter((t) => !t.id.startsWith('trade-')),
        ...backtestAnnotations.texts,
      ],
    };
    console.log('[TradingChart] Setting annotations:', {
      lines: newAnnotations.lines.length,
      rectangles: newAnnotations.rectangles.length,
    });
    setAnnotations(newAnnotations);
  }, [backtestTrades, setAnnotations]);

  // Convertir señales de CSV (MinMaxer) a marcadores de entrada/salida
  useEffect(() => {
    if (!hasSignal || data.length === 0) return;

    // Filtrar datos con señales -1 o 1
    const signalData = data.filter((d) => d.signal === -1 || d.signal === 1);
    if (signalData.length === 0) return;

    // Crear marcadores basados en las señales
    const signalMarkers: MarkerAnnotation[] = signalData.map((d) => {
      const isEntry = d.signal === -1; // -1 = mínimo = entrada (comprar)
      const style = isEntry ? ENTRY_MARKER_STYLE : EXIT_MARKER_STYLE;

      // Calcular posición del marcador (debajo para entry, arriba para exit)
      const range = d.high - d.low;
      const offset = Math.max(range * 0.3, (d.high + d.low) / 2 * 0.002);
      const price = isEntry ? d.low - offset : d.high + offset;

      return {
        id: `signal-${d.timestamp}`,
        time: d.timestamp as Time,
        price,
        ...style,
      };
    });

    // Combinar con anotaciones existentes (removiendo señales previas)
    const currentAnnotations = annotationsRef.current;
    setAnnotations({
      ...currentAnnotations,
      markers: [
        ...currentAnnotations.markers.filter((m) => !m.id.startsWith('signal-')),
        ...signalMarkers,
      ],
    });

    console.log(`[TradingChart] Loaded ${signalMarkers.length} signal markers from CSV`);
  }, [data, hasSignal, setAnnotations]);

  // Limpiar anotaciones de trades cuando se cierra el panel o se limpian trades
  const handleClearTrades = useCallback(() => {
    clearTrades();
    // Remover anotaciones de trades
    setAnnotations({
      lines: annotations.lines.filter((l) => !l.id.startsWith('trade-')),
      markers: annotations.markers,
      rectangles: annotations.rectangles.filter((r) => !r.id.startsWith('trade-')),
      texts: annotations.texts.filter((t) => !t.id.startsWith('trade-')),
    });
  }, [clearTrades, annotations, setAnnotations]);

  const handleFetchTrades = useCallback((strategyId: string) => {
    fetchTrades(strategyId);
    fetchPerformance(strategyId);
  }, [fetchTrades, fetchPerformance]);

  // Keyboard shortcuts: ESC para cancelar, Delete/Backspace para borrar seleccionado
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // No procesar si el foco está en un input
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) {
        return;
      }

      if (e.key === 'Escape') {
        setActiveTool('select');
        setPendingPoint(null);
        setDragState({
          isDragging: false,
          draggedId: null,
          dragType: null,
          initialPoint: null,
        });
        // Limpiar preview de línea de tendencia
        chartRef.current?.removeLine('preview-trend');
      }

      // Delete o Backspace para borrar objetos seleccionados
      if ((e.key === 'Delete' || e.key === 'Backspace') && selectedIds.length > 0) {
        e.preventDefault();
        removeSelected();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [setActiveTool, setPendingPoint, selectedIds, removeSelected]);

  // mouseup global para terminar drag
  useEffect(() => {
    const handleMouseUp = () => {
      if (dragState.isDragging) {
        setDragState({
          isDragging: false,
          draggedId: null,
          dragType: null,
          initialPoint: null,
        });
      }
    };
    window.addEventListener('mouseup', handleMouseUp);
    return () => window.removeEventListener('mouseup', handleMouseUp);
  }, [dragState.isDragging]);

  // mousemove global para drag de líneas diagonales (funciona más allá de las velas)
  useEffect(() => {
    if (!dragState.isDragging || !dragState.draggedId) return;
    if (dragState.dragType !== 'diagonal-start' && dragState.dragType !== 'diagonal-end' && dragState.dragType !== 'diagonal-body') return;

    const draggedId = dragState.draggedId;
    const dragType = dragState.dragType;
    const startToEndDelta = dragState.startToEndDelta;

    const handleMouseMove = (e: MouseEvent) => {
      if (!chartRef.current) return;

      const container = chartRef.current.getContainerElement();
      if (!container) return;

      const rect = container.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;

      const coords = chartRef.current.coordinatesToPriceAndTime(x, y);
      if (!coords) return;

      const line = annotationsRef.current.lines.find((l) => l.id === draggedId);
      if (!line) return;

      switch (dragType) {
        case 'diagonal-start':
          updateLine(draggedId, {
            startPoint: { time: coords.time, price: coords.price },
          });
          break;

        case 'diagonal-end':
          updateLine(draggedId, {
            endPoint: { time: coords.time, price: coords.price },
          });
          break;

        case 'diagonal-body':
          if (startToEndDelta) {
            const newStartTime = coords.time as number;
            updateLine(draggedId, {
              startPoint: { time: coords.time, price: coords.price },
              endPoint: {
                time: (newStartTime + startToEndDelta.timeDelta) as Time,
                price: coords.price + startToEndDelta.priceDelta,
              },
            });
          }
          break;
      }
    };

    window.addEventListener('mousemove', handleMouseMove);
    return () => window.removeEventListener('mousemove', handleMouseMove);
  }, [dragState.isDragging, dragState.draggedId, dragState.dragType, dragState.startToEndDelta, updateLine]);

  // mousemove global para drag de rectángulos
  useEffect(() => {
    if (!dragState.isDragging || !dragState.draggedId) return;
    const rectDragTypes = ['rect-body', 'rect-tl', 'rect-tr', 'rect-bl', 'rect-br'];
    if (!rectDragTypes.includes(dragState.dragType || '')) return;

    const draggedId = dragState.draggedId;
    const dragType = dragState.dragType;
    const startToEndDelta = dragState.startToEndDelta;

    const handleMouseMove = (e: MouseEvent) => {
      if (!chartRef.current) return;

      const container = chartRef.current.getContainerElement();
      if (!container) return;

      const rect = container.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;

      const coords = chartRef.current.coordinatesToPriceAndTime(x, y);
      if (!coords) return;

      const rectangle = annotationsRef.current.rectangles.find((r) => r.id === draggedId);
      if (!rectangle) return;

      switch (dragType) {
        case 'rect-tl': // Top-left corner
          updateRectangle(draggedId, {
            startPoint: { time: coords.time, price: coords.price },
          });
          break;

        case 'rect-br': // Bottom-right corner
          updateRectangle(draggedId, {
            endPoint: { time: coords.time, price: coords.price },
          });
          break;

        case 'rect-tr': // Top-right corner
          updateRectangle(draggedId, {
            startPoint: { time: rectangle.startPoint.time, price: coords.price },
            endPoint: { time: coords.time, price: rectangle.endPoint.price },
          });
          break;

        case 'rect-bl': // Bottom-left corner
          updateRectangle(draggedId, {
            startPoint: { time: coords.time, price: rectangle.startPoint.price },
            endPoint: { time: rectangle.endPoint.time, price: coords.price },
          });
          break;

        case 'rect-body':
          if (startToEndDelta) {
            const newStartTime = coords.time as number;
            updateRectangle(draggedId, {
              startPoint: { time: coords.time, price: coords.price },
              endPoint: {
                time: (newStartTime + startToEndDelta.timeDelta) as Time,
                price: coords.price + startToEndDelta.priceDelta,
              },
            });
          }
          break;
      }
    };

    window.addEventListener('mousemove', handleMouseMove);
    return () => window.removeEventListener('mousemove', handleMouseMove);
  }, [dragState.isDragging, dragState.draggedId, dragState.dragType, dragState.startToEndDelta, updateRectangle]);

  // Actualizar anotación mientras se arrastra
  useEffect(() => {
    if (!dragState.isDragging || !dragState.draggedId || !crosshairData) return;

    const line = annotationsRef.current.lines.find((l) => l.id === dragState.draggedId);
    if (!line) return;

    switch (dragState.dragType) {
      case 'vertical':
        // Mover la línea vertical al tiempo del crosshair
        updateLine(dragState.draggedId, {
          startPoint: { time: crosshairData.time, price: line.startPoint.price },
        });
        break;

      case 'horizontal':
        // Mover la línea horizontal al precio del crosshair
        updateLine(dragState.draggedId, {
          startPoint: { time: line.startPoint.time, price: crosshairData.price },
        });
        break;

      case 'diagonal-start':
        // Mover solo el punto de inicio
        updateLine(dragState.draggedId, {
          startPoint: { time: crosshairData.time, price: crosshairData.price },
        });
        break;

      case 'diagonal-end':
        // Mover solo el punto final
        updateLine(dragState.draggedId, {
          endPoint: { time: crosshairData.time, price: crosshairData.price },
        });
        break;

      case 'diagonal-body':
        // Mover toda la línea manteniendo la forma
        if (dragState.startToEndDelta) {
          const newStartTime = crosshairData.time as number;
          const newStartPrice = crosshairData.price;
          updateLine(dragState.draggedId, {
            startPoint: { time: crosshairData.time, price: newStartPrice },
            endPoint: {
              time: (newStartTime + dragState.startToEndDelta.timeDelta) as Time,
              price: newStartPrice + dragState.startToEndDelta.priceDelta,
            },
          });
        }
        break;
    }
  }, [crosshairData, dragState, updateLine]);

  // Cargar datos iniciales
  useEffect(() => {
    if (initialData?.length) {
      setData(initialData);
    }
  }, [initialData, setData]);

  // Estado para rastrear si el offset fue inicializado para los datos actuales
  const [offsetInitialized, setOffsetInitialized] = useState(false);
  const prevDataLengthRef = useRef(0);

  // Detectar cuando los datos cambian y resetear estado de inicializacion
  useEffect(() => {
    if (sortedCandleData.length !== prevDataLengthRef.current) {
      prevDataLengthRef.current = sortedCandleData.length;
      if (sortedCandleData.length > 0) {
        setOffsetInitialized(false);
        dataLoadedRef.current = false;
      }
    }
  }, [sortedCandleData.length]);

  // Inicializar offset cuando se cargan datos nuevos (mostrar velas mas recientes)
  useEffect(() => {
    if (sortedCandleData.length > 0 && !offsetInitialized) {
      if (useWindowing) {
        // Iniciar mostrando las velas mas recientes
        const start = Math.max(0, sortedCandleData.length - WINDOW_SIZE);
        setDataOffset(start);
      }
      setOffsetInitialized(true);
    }
  }, [sortedCandleData.length, useWindowing, offsetInitialized]);

  // Actualizar chart cuando cambian los datos o el offset
  useEffect(() => {
    if (!chartRef.current || windowedCandleData.length === 0) return;
    // Esperar a que el offset este inicializado antes de cargar datos
    if (!offsetInitialized) return;

    // Marcar que estamos cargando datos para evitar loops de eventos
    isLoadingDataRef.current = true;

    const offsetChanged = dataOffset !== prevDataOffsetRef.current;

    chartRef.current.setCandleData(windowedCandleData);
    // Solo mostrar volumen si los datos lo tienen Y el indicador de volumen está activo
    const volumeIndicatorActive = indicators.some((i) => i.type === 'volume' && i.visible);
    if (hasVolume && volumeIndicatorActive) {
      chartRef.current.setVolumeData(windowedVolumeData);
    } else {
      // Limpiar volumen si no está activo
      chartRef.current.setVolumeData([]);
    }

    // Si hay un rango pendiente (calculado antes del cambio de offset), aplicarlo
    if (offsetChanged && pendingRangeRef.current && dataLoadedRef.current) {
      const pendingRange = pendingRangeRef.current;

      // Clamp values to valid range
      let adjustedFrom = Math.max(0, pendingRange.from);
      let adjustedTo = Math.min(windowedCandleData.length, pendingRange.to);

      // Ensure we have a valid range
      if (adjustedTo > adjustedFrom) {
        chartRef.current.setVisibleLogicalRange({ from: adjustedFrom, to: adjustedTo });
      }

      // Clear the pending range
      pendingRangeRef.current = null;
    }

    // Actualizar el offset anterior
    prevDataOffsetRef.current = dataOffset;

    // Solo hacer fitContent en la carga inicial
    if (!dataLoadedRef.current) {
      chartRef.current.fitContent();
      dataLoadedRef.current = true;
    }

    // Desmarcar carga de datos después de un pequeño delay para permitir que los eventos se procesen
    setTimeout(() => {
      isLoadingDataRef.current = false;
    }, 100);
  }, [windowedCandleData, windowedVolumeData, hasVolume, offsetInitialized, dataOffset, indicators]);

  // Actualizar overlays (EMA, SMA, VWMA, VWAP - simple line indicators)
  useEffect(() => {
    if (!chartRef.current) return;

    calculatedIndicators
      .filter((ind) => ind.type === 'ema' || ind.type === 'sma' || ind.type === 'vwma' || ind.type === 'vwap')
      .forEach((ind) => {
        const lineData = (ind.data as IndicatorResult[]).map((d) => ({
          time: d.time,
          value: d.value,
        }));
        chartRef.current?.setLineData(ind.id, lineData, ind.color);
      });

    // Bollinger Bands - draw 3 lines
    calculatedIndicators
      .filter((ind) => ind.type === 'bollinger')
      .forEach((ind) => {
        const bbData = ind.data as BollingerResult[];
        const baseColor = ind.color;

        // Upper band
        const upperData = bbData.map((d) => ({ time: d.time, value: d.upper }));
        chartRef.current?.setLineData(`${ind.id}-upper`, upperData, baseColor, 1);

        // Middle band (SMA)
        const middleData = bbData.map((d) => ({ time: d.time, value: d.middle }));
        chartRef.current?.setLineData(`${ind.id}-middle`, middleData, baseColor, 2);

        // Lower band
        const lowerData = bbData.map((d) => ({ time: d.time, value: d.lower }));
        chartRef.current?.setLineData(`${ind.id}-lower`, lowerData, baseColor, 1);
      });

    // Keltner Channels - draw 3 lines (same pattern as Bollinger)
    calculatedIndicators
      .filter((ind) => ind.type === 'keltnerChannels')
      .forEach((ind) => {
        const kcData = ind.data as KeltnerChannelsResult[];
        const baseColor = ind.color;

        const upperData = kcData.map((d) => ({ time: d.time, value: d.upper }));
        chartRef.current?.setLineData(`${ind.id}-upper`, upperData, baseColor, 1);

        const middleData = kcData.map((d) => ({ time: d.time, value: d.middle }));
        chartRef.current?.setLineData(`${ind.id}-middle`, middleData, baseColor, 2);

        const lowerData = kcData.map((d) => ({ time: d.time, value: d.lower }));
        chartRef.current?.setLineData(`${ind.id}-lower`, lowerData, baseColor, 1);
      });

    // Donchian Channels - draw 3 lines (same pattern as Bollinger)
    calculatedIndicators
      .filter((ind) => ind.type === 'donchianChannels')
      .forEach((ind) => {
        const dcData = ind.data as DonchianChannelsResult[];
        const baseColor = ind.color;

        const upperData = dcData.map((d) => ({ time: d.time, value: d.upper }));
        chartRef.current?.setLineData(`${ind.id}-upper`, upperData, baseColor, 1);

        const middleData = dcData.map((d) => ({ time: d.time, value: d.middle }));
        chartRef.current?.setLineData(`${ind.id}-middle`, middleData, baseColor, 2);

        const lowerData = dcData.map((d) => ({ time: d.time, value: d.lower }));
        chartRef.current?.setLineData(`${ind.id}-lower`, lowerData, baseColor, 1);
      });

    // Parabolic SAR - draw as a single line (color changes are not supported in lightweight-charts line series)
    calculatedIndicators
      .filter((ind) => ind.type === 'parabolicSar')
      .forEach((ind) => {
        const psarData = ind.data as ParabolicSARResult[];
        const lineData = psarData.map((d) => ({ time: d.time, value: d.sar }));
        chartRef.current?.setLineData(ind.id, lineData, ind.color, 1);
      });

    // Supertrend - draw as a single line
    calculatedIndicators
      .filter((ind) => ind.type === 'supertrend')
      .forEach((ind) => {
        const stData = ind.data as SupertrendResult[];
        const lineData = stData.map((d) => ({ time: d.time, value: d.supertrend }));
        chartRef.current?.setLineData(ind.id, lineData, ind.color, 2);
      });

    // Ichimoku - draw 5 lines (tenkanSen, kijunSen, senkouSpanA, senkouSpanB, chikouSpan)
    calculatedIndicators
      .filter((ind) => ind.type === 'ichimoku')
      .forEach((ind) => {
        const ichiData = ind.data as IchimokuResult[];

        // Tenkan-sen (conversion line) - typically blue
        const tenkanData = ichiData.map((d) => ({ time: d.time, value: d.tenkanSen }));
        chartRef.current?.setLineData(`${ind.id}-tenkan`, tenkanData, '#2196F3', 1);

        // Kijun-sen (base line) - typically red
        const kijunData = ichiData.map((d) => ({ time: d.time, value: d.kijunSen }));
        chartRef.current?.setLineData(`${ind.id}-kijun`, kijunData, '#FF5722', 1);

        // Senkou Span A (leading span A) - typically green
        const senkouAData = ichiData.map((d) => ({ time: d.time, value: d.senkouSpanA }));
        chartRef.current?.setLineData(`${ind.id}-senkouA`, senkouAData, '#4CAF50', 1);

        // Senkou Span B (leading span B) - typically red
        const senkouBData = ichiData.map((d) => ({ time: d.time, value: d.senkouSpanB }));
        chartRef.current?.setLineData(`${ind.id}-senkouB`, senkouBData, '#f44336', 1);

        // Chikou Span (lagging span) - typically purple
        const chikouData = ichiData.map((d) => ({ time: d.time, value: d.chikouSpan }));
        chartRef.current?.setLineData(`${ind.id}-chikou`, chikouData, '#9C27B0', 1);
      });

    // Pivot Points - draw as horizontal price lines (P, R1, R2, R3, S1, S2, S3)
    calculatedIndicators
      .filter((ind) => ind.type === 'pivotPoints')
      .forEach((ind) => {
        const ppData = ind.data as PivotPointsResult[];
        if (ppData.length === 0) return;

        // Pivot (main) - yellow
        const pivotData = ppData.map((d) => ({ time: d.time, value: d.pivot }));
        chartRef.current?.setLineData(`${ind.id}-pivot`, pivotData, '#FFC107', 2);

        // Resistances - red shades
        const r1Data = ppData.map((d) => ({ time: d.time, value: d.r1 }));
        chartRef.current?.setLineData(`${ind.id}-r1`, r1Data, '#ef5350', 1);

        const r2Data = ppData.map((d) => ({ time: d.time, value: d.r2 }));
        chartRef.current?.setLineData(`${ind.id}-r2`, r2Data, '#e53935', 1);

        const r3Data = ppData.map((d) => ({ time: d.time, value: d.r3 }));
        chartRef.current?.setLineData(`${ind.id}-r3`, r3Data, '#c62828', 1);

        // Supports - green shades
        const s1Data = ppData.map((d) => ({ time: d.time, value: d.s1 }));
        chartRef.current?.setLineData(`${ind.id}-s1`, s1Data, '#66bb6a', 1);

        const s2Data = ppData.map((d) => ({ time: d.time, value: d.s2 }));
        chartRef.current?.setLineData(`${ind.id}-s2`, s2Data, '#43a047', 1);

        const s3Data = ppData.map((d) => ({ time: d.time, value: d.s3 }));
        chartRef.current?.setLineData(`${ind.id}-s3`, s3Data, '#2e7d32', 1);
      });
  }, [calculatedIndicators]);

  // Actualizar RSI integrado en el chart (comparte el mismo time scale)
  useEffect(() => {
    if (!chartRef.current) return;

    const rsiIndicator = calculatedIndicators.find(
      (ind) => ind.type === 'rsi' && indicators.find((i) => i.id === ind.id)?.visible
    );

    if (rsiIndicator) {
      const rsiConfig = indicators.find((i) => i.id === rsiIndicator.id);
      const params = rsiConfig?.params || {};

      chartRef.current.setRSIData(
        rsiIndicator.data as IndicatorResult[],
        rsiIndicator.color,
        (params.overbought as number) ?? 70,
        (params.oversold as number) ?? 30,
        params.sellThreshold as number | undefined
      );
    } else {
      // Remover RSI si no está visible
      chartRef.current.removeRSI();
    }
  }, [calculatedIndicators, indicators]);

  // Actualizar Stochastic integrado en el chart
  useEffect(() => {
    if (!chartRef.current) return;

    const stochIndicator = calculatedIndicators.find(
      (ind) => ind.type === 'stochastic' && indicators.find((i) => i.id === ind.id)?.visible
    );

    if (stochIndicator) {
      const stochData = stochIndicator.data as StochasticResult[];
      const kLineData = stochData.map(d => ({ time: d.time, value: d.k }));
      const dLineData = stochData.map(d => ({ time: d.time, value: d.d }));

      chartRef.current.setOscillatorData(
        stochIndicator.id,
        [
          { data: kLineData, color: stochIndicator.color, lineWidth: 2 },
          { data: dLineData, color: '#FF9800', lineWidth: 1 },
        ],
        { upperLine: 80, lowerLine: 20 }
      );
    } else {
      // Buscar y remover cualquier stochastic que ya no esté visible
      const allStochIds = indicators
        .filter(i => i.type === 'stochastic' && !i.visible)
        .map(i => i.id);
      allStochIds.forEach(id => chartRef.current?.removeOscillator(id));
    }
  }, [calculatedIndicators, indicators]);

  // Actualizar Williams %R integrado en el chart
  useEffect(() => {
    if (!chartRef.current) return;

    const willrIndicator = calculatedIndicators.find(
      (ind) => ind.type === 'williamsR' && indicators.find((i) => i.id === ind.id)?.visible
    );

    if (willrIndicator) {
      const willrData = willrIndicator.data as TimeSeriesData[];
      chartRef.current.setOscillatorData(
        willrIndicator.id,
        [{ data: willrData, color: willrIndicator.color, lineWidth: 2 }],
        { upperLine: -20, lowerLine: -80 } // Williams %R va de -100 a 0
      );
    } else {
      // Buscar y remover cualquier williamsR que ya no esté visible
      const allWillrIds = indicators
        .filter(i => i.type === 'williamsR' && !i.visible)
        .map(i => i.id);
      allWillrIds.forEach(id => chartRef.current?.removeOscillator(id));
    }
  }, [calculatedIndicators, indicators]);

  // Actualizar ADX integrado en el chart
  useEffect(() => {
    if (!chartRef.current) return;

    const adxIndicator = calculatedIndicators.find(
      (ind) => ind.type === 'adx' && indicators.find((i) => i.id === ind.id)?.visible
    );

    if (adxIndicator) {
      const adxData = adxIndicator.data as ADXResult[];
      const adxLine = adxData.map(d => ({ time: d.time, value: d.adx }));
      const plusDiLine = adxData.map(d => ({ time: d.time, value: d.plusDi }));
      const minusDiLine = adxData.map(d => ({ time: d.time, value: d.minusDi }));

      chartRef.current.setOscillatorData(
        adxIndicator.id,
        [
          { data: adxLine, color: adxIndicator.color, lineWidth: 2 },
          { data: plusDiLine, color: '#26a69a', lineWidth: 1 },
          { data: minusDiLine, color: '#ef5350', lineWidth: 1 },
        ],
        { upperLine: 25, lowerLine: undefined } // Linea de referencia en 25
      );
    } else {
      // Buscar y remover cualquier ADX que ya no esté visible
      const allAdxIds = indicators
        .filter(i => i.type === 'adx' && !i.visible)
        .map(i => i.id);
      allAdxIds.forEach(id => chartRef.current?.removeOscillator(id));
    }
  }, [calculatedIndicators, indicators]);

  // Actualizar CMF integrado en el chart
  useEffect(() => {
    if (!chartRef.current) return;

    const cmfIndicator = calculatedIndicators.find(
      (ind) => ind.type === 'cmf' && indicators.find((i) => i.id === ind.id)?.visible
    );

    if (cmfIndicator) {
      const cmfData = cmfIndicator.data as TimeSeriesData[];
      chartRef.current.setOscillatorData(
        cmfIndicator.id,
        [{ data: cmfData, color: cmfIndicator.color, lineWidth: 2 }],
        { upperLine: 0.05, lowerLine: -0.05 } // CMF rango tipico -1 a 1, lineas de referencia
      );
    } else {
      const allCmfIds = indicators
        .filter(i => i.type === 'cmf' && !i.visible)
        .map(i => i.id);
      allCmfIds.forEach(id => chartRef.current?.removeOscillator(id));
    }
  }, [calculatedIndicators, indicators]);

  // Actualizar MFI integrado en el chart
  useEffect(() => {
    if (!chartRef.current) return;

    const mfiIndicator = calculatedIndicators.find(
      (ind) => ind.type === 'mfi' && indicators.find((i) => i.id === ind.id)?.visible
    );

    if (mfiIndicator) {
      const mfiData = mfiIndicator.data as TimeSeriesData[];
      chartRef.current.setOscillatorData(
        mfiIndicator.id,
        [{ data: mfiData, color: mfiIndicator.color, lineWidth: 2 }],
        { upperLine: 80, lowerLine: 20 } // MFI similar a RSI (0-100)
      );
    } else {
      const allMfiIds = indicators
        .filter(i => i.type === 'mfi' && !i.visible)
        .map(i => i.id);
      allMfiIds.forEach(id => chartRef.current?.removeOscillator(id));
    }
  }, [calculatedIndicators, indicators]);

  // Actualizar OBV integrado en el chart
  useEffect(() => {
    if (!chartRef.current) return;

    const obvIndicator = calculatedIndicators.find(
      (ind) => ind.type === 'obv' && indicators.find((i) => i.id === ind.id)?.visible
    );

    if (obvIndicator) {
      const obvData = obvIndicator.data as TimeSeriesData[];
      chartRef.current.setOscillatorData(
        obvIndicator.id,
        [{ data: obvData, color: obvIndicator.color, lineWidth: 2 }],
        { upperLine: undefined, lowerLine: undefined } // OBV no tiene lineas de referencia
      );
    } else {
      const allObvIds = indicators
        .filter(i => i.type === 'obv' && !i.visible)
        .map(i => i.id);
      allObvIds.forEach(id => chartRef.current?.removeOscillator(id));
    }
  }, [calculatedIndicators, indicators]);

  // Actualizar indicadores ML de probabilidad (osciladores en panel inferior)
  useEffect(() => {
    if (!chartRef.current) return;

    // Dibujar indicadores ML visibles como osciladores
    processedMLIndicators.forEach((mlInd) => {
      if (mlInd.data.length > 0) {
        const lineData = mlInd.data
          .filter((d) => d.time != null && d.value != null && !isNaN(d.value))
          .map((d) => ({
            time: d.time,
            value: d.value,
          }));

        if (lineData.length > 0) {
          // Get threshold from indicator config
          const indConfig = indicators.find((i) => i.id === mlInd.id);
          const threshold = (indConfig?.params?.threshold as number) ??
            (mlInd.type === 'probMinimo' ? 80 : 75);

          chartRef.current?.setOscillatorData(
            mlInd.id,
            [{ data: lineData, color: mlInd.color, lineWidth: 2 }],
            { upperLine: threshold, lowerLine: 0, upperLineColor: mlInd.color + '80' }
          );
        }
      }
    });

    // Eliminar indicadores ML que ya no están visibles
    indicators
      .filter((i) => (i.type === 'probMinimo' || i.type === 'probMaximo') && !i.visible)
      .forEach((ind) => {
        chartRef.current?.removeOscillator(ind.id);
      });
  }, [processedMLIndicators, indicators]);

  // Sincronizar price lines con anotaciones horizontales
  useEffect(() => {
    if (!chartRef.current) return;

    // Limpiar líneas existentes
    chartRef.current.clearAllPriceLines();

    // Añadir líneas horizontales
    const lines = annotations.lines || [];
    lines
      .filter((line) => line.type === 'horizontal')
      .forEach((line) => {
        // Resaltar línea seleccionada
        const isSelected = selectedIds.includes(line.id);
        const lineWidth = isSelected ? Math.min(line.lineWidth + 1, 4) : line.lineWidth;
        const color = isSelected ? '#00E5FF' : line.color;

        chartRef.current?.addPriceLine(
          line.id,
          line.startPoint.price,
          color,
          lineWidth,
          line.lineStyle === 'dashed' ? 2 : line.lineStyle === 'dotted' ? 3 : 0,
          line.label
        );
      });
  }, [annotations.lines, selectedIds]);

  // Sincronizar marcadores con el gráfico
  useEffect(() => {
    if (!chartRef.current) return;
    const markers = annotations.markers || [];

    // Convertir MarkerAnnotation a ChartMarker y ordenar por tiempo (requisito de lightweight-charts)
    // Los marcadores seleccionados se muestran con tamaño mayor y borde
    const chartMarkers = markers
      .map((m) => {
        const isSelected = selectedIds.includes(m.id);
        return {
          time: m.time,
          position: m.tradeType === 'entry' ? 'belowBar' as const :
                    m.tradeType === 'exit' ? 'aboveBar' as const : 'inBar' as const,
          shape: m.shape,
          color: isSelected ? '#FFFFFF' : m.color, // Blanco cuando está seleccionado
          text: isSelected ? '●' : (m.text || ''), // Indicador visual de selección
          size: isSelected ? (m.size + 1) : m.size, // Más grande cuando está seleccionado
        };
      })
      .sort((a, b) => Number(a.time) - Number(b.time));

    chartRef.current.setMarkers(chartMarkers);
  }, [annotations.markers, selectedIds]);

  // Estado para líneas de tendencia en coordenadas de pantalla (para SVG overlay)
  const [trendLinePositions, setTrendLinePositions] = useState<
    Array<{
      id: string;
      x1: number;
      y1: number;
      x2: number;
      y2: number;
      color: string;
      lineWidth: number;
      isSelected: boolean;
    }>
  >([]);

  // Función helper para extender una línea hasta los bordes del chart
  const extendLineToEdges = useCallback((
    px1: number, py1: number, px2: number, py2: number, chartWidth: number, chartHeight: number
  ) => {
    const dx = px2 - px1;
    const dy = py2 - py1;

    let extX1 = px1, extY1 = py1, extX2 = px2, extY2 = py2;

    if (Math.abs(dx) > 0.001) {
      const slope = dy / dx;
      extX1 = 0;
      extY1 = py1 + slope * (0 - px1);
      extX2 = chartWidth;
      extY2 = py1 + slope * (chartWidth - px1);
    } else {
      extY1 = 0;
      extY2 = chartHeight;
    }

    return { extX1, extY1, extX2, extY2 };
  }, []);

  // Calcular posiciones de líneas de tendencia y extenderlas hasta los bordes
  useEffect(() => {
    if (!chartRef.current) {
      setTrendLinePositions([]);
      return;
    }

    const lines = annotations.lines || [];
    // Filtrar lineas diagonales que estan en la ventana visible
    const allDiagonals = lines.filter((line) => line.type === 'diagonal' && line.endPoint);
    const diagonalLines = allDiagonals.filter((line) => {
      // Usar isInWindow para filtrar por ventana visible
      const startTime = line.startPoint.time as number;
      const endTime = (line.endPoint as { time: number; price: number }).time as number;
      return isInWindow(Math.min(startTime, endTime), Math.max(startTime, endTime));
    });
    if (allDiagonals.length > 0 && allDiagonals.length !== diagonalLines.length) {
      console.log('[TradingChart] Diagonal lines filtered:', {
        total: allDiagonals.length,
        visible: diagonalLines.length,
        windowStart: windowStartTime,
        windowEnd: windowEndTime,
      });
    }
    const chartDimensions = chartRef.current.getChartDimensions();

    if (!chartDimensions) {
      setTrendLinePositions([]);
      return;
    }

    const positions = diagonalLines
      .map((line) => {
        if (!line.endPoint) return null;

        let px1: number, py1: number, px2: number, py2: number;

        // Durante el drag de una línea diagonal, usar crosshairDataRef para el punto que se está moviendo
        const isDraggingThisLine = dragState.isDragging && dragState.draggedId === line.id;
        const currentCrosshair = crosshairDataRef.current;

        if (isDraggingThisLine && currentCrosshair) {
          const crossX = chartRef.current?.timeToCoordinate(currentCrosshair.time);
          const crossY = chartRef.current?.priceToCoordinate(currentCrosshair.price);

          if (crossX !== null && crossX !== undefined && crossY !== null && crossY !== undefined) {
            if (dragState.dragType === 'diagonal-start') {
              px1 = crossX;
              py1 = crossY;
              const x2 = chartRef.current?.timeToCoordinate(line.endPoint.time);
              const y2 = chartRef.current?.priceToCoordinate(line.endPoint.price);
              if (x2 === null || x2 === undefined || y2 === null || y2 === undefined) return null;
              px2 = x2;
              py2 = y2;
            } else if (dragState.dragType === 'diagonal-end') {
              const x1 = chartRef.current?.timeToCoordinate(line.startPoint.time);
              const y1 = chartRef.current?.priceToCoordinate(line.startPoint.price);
              if (x1 === null || x1 === undefined || y1 === null || y1 === undefined) return null;
              px1 = x1;
              py1 = y1;
              px2 = crossX;
              py2 = crossY;
            } else if (dragState.dragType === 'diagonal-body' && dragState.startToEndDelta) {
              px1 = crossX;
              py1 = crossY;
              // Calcular el segundo punto basado en el delta
              const newEndTime = (currentCrosshair.time as number) + dragState.startToEndDelta.timeDelta;
              const newEndPrice = currentCrosshair.price + dragState.startToEndDelta.priceDelta;
              const x2 = chartRef.current?.timeToCoordinate(newEndTime as Time);
              const y2 = chartRef.current?.priceToCoordinate(newEndPrice);
              if (x2 === null || x2 === undefined || y2 === null || y2 === undefined) {
                // Si el segundo punto está fuera de vista, calcular aproximadamente
                px2 = crossX + (dragState.startToEndDelta.timeDelta > 0 ? 100 : -100);
                py2 = crossY + (chartDimensions.height * dragState.startToEndDelta.priceDelta / 10000);
              } else {
                px2 = x2;
                py2 = y2;
              }
            } else {
              return null;
            }
          } else {
            return null;
          }
        } else {
          // No está siendo arrastrada, usar coordenadas normales
          const x1 = chartRef.current?.timeToCoordinate(line.startPoint.time);
          const y1 = chartRef.current?.priceToCoordinate(line.startPoint.price);
          const x2 = chartRef.current?.timeToCoordinate(line.endPoint.time);
          const y2 = chartRef.current?.priceToCoordinate(line.endPoint.price);

          if (x1 === null || x1 === undefined || y1 === null || y1 === undefined ||
              x2 === null || x2 === undefined || y2 === null || y2 === undefined) return null;

          px1 = x1;
          py1 = y1;
          px2 = x2;
          py2 = y2;
        }

        const isSelected = selectedIds.includes(line.id);
        const isTradeLine = line.id.startsWith('trade-');

        // Las líneas de trades NO se extienden, solo conectan entrada-salida
        let finalX1 = px1, finalY1 = py1, finalX2 = px2, finalY2 = py2;
        if (!isTradeLine) {
          const { extX1, extY1, extX2, extY2 } = extendLineToEdges(
            px1, py1, px2, py2, chartDimensions.width, chartDimensions.height
          );
          finalX1 = extX1;
          finalY1 = extY1;
          finalX2 = extX2;
          finalY2 = extY2;
        }

        return {
          id: line.id,
          x1: finalX1,
          y1: finalY1,
          x2: finalX2,
          y2: finalY2,
          color: isSelected ? '#00E5FF' : line.color,
          lineWidth: isSelected ? Math.min(line.lineWidth + 1, 4) : line.lineWidth,
          isSelected,
        };
      })
      .filter((pos): pos is NonNullable<typeof pos> => pos !== null);

    setTrendLinePositions(positions);
    // crosshairData accedido via ref para evitar re-renders excesivos en cada movimiento del mouse
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [annotations.lines, selectedIds, visibleLogicalRange, dragState, extendLineToEdges, isInWindow]);

  // Estado para posiciones de líneas verticales (calculadas en coordenadas de pantalla)
  const [verticalLinePositions, setVerticalLinePositions] = useState<
    Array<{ id: string; x: number; color: string; lineWidth: number; lineStyle: string; isSelected: boolean }>
  >([]);

  // Calcular posiciones de líneas verticales
  useEffect(() => {
    if (!chartRef.current) {
      setVerticalLinePositions([]);
      return;
    }

    const lines = annotations.lines || [];
    // Filtrar lineas verticales en la ventana visible
    const verticalLines = lines.filter((line) => {
      if (line.type !== 'vertical') return false;
      return isInWindow(line.startPoint.time as number);
    });

    const positions = verticalLines
      .map((line) => {
        const x = chartRef.current?.timeToCoordinate(line.startPoint.time);
        if (x === null || x === undefined) return null;

        const isSelected = selectedIds.includes(line.id);
        return {
          id: line.id,
          x,
          color: isSelected ? '#00E5FF' : line.color,
          lineWidth: isSelected ? Math.min(line.lineWidth + 1, 4) : line.lineWidth,
          lineStyle: line.lineStyle,
          isSelected,
        };
      })
      .filter((pos): pos is NonNullable<typeof pos> => pos !== null);

    setVerticalLinePositions(positions);
  }, [annotations.lines, selectedIds, visibleLogicalRange, isInWindow]); // Recalcular cuando cambie el rango visible

  // Estado para posiciones de líneas horizontales (calculadas en coordenadas de pantalla)
  const [horizontalLinePositions, setHorizontalLinePositions] = useState<
    Array<{ id: string; y: number; price: number; color: string; lineWidth: number; lineStyle: string; isSelected: boolean }>
  >([]);

  // Calcular posiciones de líneas horizontales
  useEffect(() => {
    if (!chartRef.current) {
      setHorizontalLinePositions([]);
      return;
    }

    const lines = annotations.lines || [];
    const horizontalLines = lines.filter((line) => line.type === 'horizontal');

    const positions = horizontalLines
      .map((line) => {
        const y = chartRef.current?.priceToCoordinate(line.startPoint.price);
        if (y === null || y === undefined) return null;

        const isSelected = selectedIds.includes(line.id);
        return {
          id: line.id,
          y,
          price: line.startPoint.price,
          color: isSelected ? '#00E5FF' : line.color,
          lineWidth: isSelected ? Math.min(line.lineWidth + 1, 4) : line.lineWidth,
          lineStyle: line.lineStyle,
          isSelected,
        };
      })
      .filter((pos): pos is NonNullable<typeof pos> => pos !== null);

    setHorizontalLinePositions(positions);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [annotations.lines, selectedIds, visibleLogicalRange]); // Recalcular cuando cambie el rango o escala

  // Estado para posición del Train/Test Split Overlay
  const [trainTestOverlayPosition, setTrainTestOverlayPosition] = useState<{
    splitX: number | null;
    dataStartX: number | null;
    dataEndX: number | null;
  } | null>(null);

  // Ref para throttling del cálculo de overlay
  const overlayUpdatePendingRef = useRef(false);
  const lastOverlayPositionRef = useRef<{ splitX: number | null; dataStartX: number | null; dataEndX: number | null } | null>(null);

  // Calcular posición del Train/Test Split Overlay basado en datos reales (con throttling)
  useEffect(() => {
    if (!chartRef.current || trainTestSplit === null || trainTestSplit === undefined || sortedCandleData.length === 0) {
      setTrainTestOverlayPosition(null);
      lastOverlayPositionRef.current = null;
      return;
    }

    // Throttle: solo actualizar si no hay una actualización pendiente
    if (overlayUpdatePendingRef.current) return;
    overlayUpdatePendingRef.current = true;

    // Usar requestAnimationFrame para batch con el render del navegador
    requestAnimationFrame(() => {
      overlayUpdatePendingRef.current = false;

      if (!chartRef.current) return;

      // Calcular el índice del split basado en el porcentaje
      const splitIndex = Math.floor(sortedCandleData.length * (trainTestSplit / 100));
      const clampedIndex = Math.min(Math.max(0, splitIndex), sortedCandleData.length - 1);

      // Obtener timestamps
      const firstCandle = sortedCandleData[0];
      const lastCandle = sortedCandleData[sortedCandleData.length - 1];
      const splitCandle = sortedCandleData[clampedIndex];

      if (!firstCandle || !lastCandle || !splitCandle) {
        setTrainTestOverlayPosition(null);
        lastOverlayPositionRef.current = null;
        return;
      }

      // Convertir a coordenadas de pantalla
      const dataStartX = chartRef.current.timeToCoordinate(firstCandle.time);
      const dataEndX = chartRef.current.timeToCoordinate(lastCandle.time);
      const splitX = chartRef.current.timeToCoordinate(splitCandle.time);

      const newPosition = {
        splitX: splitX ?? null,
        dataStartX: dataStartX ?? null,
        dataEndX: dataEndX ?? null,
      };

      // Solo actualizar estado si la posición cambió significativamente (> 1px)
      const lastPos = lastOverlayPositionRef.current;
      const positionChanged = !lastPos ||
        Math.abs((newPosition.splitX ?? 0) - (lastPos.splitX ?? 0)) > 1 ||
        Math.abs((newPosition.dataStartX ?? 0) - (lastPos.dataStartX ?? 0)) > 1 ||
        Math.abs((newPosition.dataEndX ?? 0) - (lastPos.dataEndX ?? 0)) > 1;

      if (positionChanged) {
        lastOverlayPositionRef.current = newPosition;
        setTrainTestOverlayPosition(newPosition);
      }
    });
  }, [trainTestSplit, sortedCandleData, visibleLogicalRange]); // Recalcular cuando cambie el split, datos o rango visible

  // Estado para posiciones de rectángulos (calculadas en coordenadas de pantalla)
  const [rectanglePositions, setRectanglePositions] = useState<
    Array<{
      id: string;
      x: number;
      y: number;
      width: number;
      height: number;
      color: string;
      fillColor: string;
      lineWidth: number;
      isSelected: boolean;
    }>
  >([]);

  // Estado para preview de rectángulo mientras se crea
  const [rectanglePreview, setRectanglePreview] = useState<{
    x: number;
    y: number;
    width: number;
    height: number;
  } | null>(null);

  // Calcular posiciones de rectángulos
  useEffect(() => {
    if (!chartRef.current) {
      setRectanglePositions([]);
      return;
    }

    // Filtrar rectangulos en la ventana visible
    const rectangles = (annotations.rectangles || []).filter((rect) => {
      const startTime = rect.startPoint.time as number;
      const endTime = rect.endPoint.time as number;
      return isInWindow(Math.min(startTime, endTime), Math.max(startTime, endTime));
    });

    const positions = rectangles
      .map((rect) => {
        const x1 = chartRef.current?.timeToCoordinate(rect.startPoint.time);
        const y1 = chartRef.current?.priceToCoordinate(rect.startPoint.price);
        const x2 = chartRef.current?.timeToCoordinate(rect.endPoint.time);
        const y2 = chartRef.current?.priceToCoordinate(rect.endPoint.price);

        if (x1 === null || x1 === undefined || y1 === null || y1 === undefined ||
            x2 === null || x2 === undefined || y2 === null || y2 === undefined) return null;

        const isSelected = selectedIds.includes(rect.id);
        const minX = Math.min(x1, x2);
        const minY = Math.min(y1, y2);
        const width = Math.abs(x2 - x1);
        const height = Math.abs(y2 - y1);

        return {
          id: rect.id,
          x: minX,
          y: minY,
          width,
          height,
          color: isSelected ? '#00E5FF' : rect.color,
          fillColor: isSelected ? 'rgba(0, 229, 255, 0.1)' : rect.fillColor,
          lineWidth: isSelected ? Math.min(rect.lineWidth + 1, 4) : rect.lineWidth,
          isSelected,
        };
      })
      .filter((pos): pos is NonNullable<typeof pos> => pos !== null);

    setRectanglePositions(positions);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [annotations.rectangles, selectedIds, visibleLogicalRange, isInWindow]);

  // Calcular preview de rectángulo mientras se crea
  useEffect(() => {
    const currentCrosshair = crosshairDataRef.current;
    if (!chartRef.current || activeTool !== 'rectangle' || !pendingPoint || !currentCrosshair) {
      setRectanglePreview(null);
      return;
    }

    const x1 = chartRef.current.timeToCoordinate(pendingPoint.time);
    const y1 = chartRef.current.priceToCoordinate(pendingPoint.price);
    const x2 = chartRef.current.timeToCoordinate(currentCrosshair.time);
    const y2 = chartRef.current.priceToCoordinate(currentCrosshair.price);

    if (x1 === null || y1 === null || x2 === null || y2 === null) {
      setRectanglePreview(null);
      return;
    }

    const minX = Math.min(x1, x2);
    const minY = Math.min(y1, y2);
    const width = Math.abs(x2 - x1);
    const height = Math.abs(y2 - y1);

    setRectanglePreview({ x: minX, y: minY, width, height });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTool, pendingPoint]);

  // Estado para handles de líneas diagonales (puntos de arrastre)
  const [diagonalHandles, setDiagonalHandles] = useState<
    Array<{
      lineId: string;
      startX: number;
      startY: number;
      endX: number;
      endY: number;
    }> | null
  >(null);

  // Calcular handles para línea diagonal seleccionada (solo cuando hay 1 seleccionada)
  useEffect(() => {
    if (!chartRef.current || activeTool !== 'select' || selectedIds.length !== 1) {
      setDiagonalHandles(null);
      return;
    }

    const lines = annotations.lines || [];
    const selectedLine = lines.find((l) => l.id === selectedIds[0] && l.type === 'diagonal' && l.endPoint);

    if (!selectedLine || !selectedLine.endPoint) {
      setDiagonalHandles(null);
      return;
    }

    const startX = chartRef.current.timeToCoordinate(selectedLine.startPoint.time);
    const startY = chartRef.current.priceToCoordinate(selectedLine.startPoint.price);
    const endX = chartRef.current.timeToCoordinate(selectedLine.endPoint.time);
    const endY = chartRef.current.priceToCoordinate(selectedLine.endPoint.price);

    if (startX === null || startY === null || endX === null || endY === null) {
      setDiagonalHandles(null);
      return;
    }

    setDiagonalHandles([{
      lineId: selectedLine.id,
      startX,
      startY,
      endX,
      endY,
    }]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [annotations.lines, selectedIds, activeTool, visibleLogicalRange]);

  // Estado para handles de rectángulos (4 esquinas)
  const [rectangleHandles, setRectangleHandles] = useState<
    Array<{
      rectId: string;
      tlX: number; tlY: number; // top-left
      trX: number; trY: number; // top-right
      blX: number; blY: number; // bottom-left
      brX: number; brY: number; // bottom-right
    }> | null
  >(null);

  // Calcular handles para rectángulo seleccionado (solo cuando hay 1 seleccionado)
  useEffect(() => {
    if (!chartRef.current || activeTool !== 'select' || selectedIds.length !== 1) {
      setRectangleHandles(null);
      return;
    }

    const rectangles = annotations.rectangles || [];
    const selectedRect = rectangles.find((r) => r.id === selectedIds[0]);

    if (!selectedRect) {
      setRectangleHandles(null);
      return;
    }

    const x1 = chartRef.current.timeToCoordinate(selectedRect.startPoint.time);
    const y1 = chartRef.current.priceToCoordinate(selectedRect.startPoint.price);
    const x2 = chartRef.current.timeToCoordinate(selectedRect.endPoint.time);
    const y2 = chartRef.current.priceToCoordinate(selectedRect.endPoint.price);

    if (x1 === null || y1 === null || x2 === null || y2 === null) {
      setRectangleHandles(null);
      return;
    }

    // Calcular las 4 esquinas (pueden estar en cualquier orden)
    const minX = Math.min(x1, x2);
    const maxX = Math.max(x1, x2);
    const minY = Math.min(y1, y2);
    const maxY = Math.max(y1, y2);

    setRectangleHandles([{
      rectId: selectedRect.id,
      tlX: minX, tlY: minY, // top-left (visualmente)
      trX: maxX, trY: minY, // top-right
      blX: minX, blY: maxY, // bottom-left
      brX: maxX, brY: maxY, // bottom-right
    }]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [annotations.rectangles, selectedIds, activeTool, visibleLogicalRange]);

  // Generar configuración actual
  const getCurrentConfig = useCallback((): ChartConfig => {
    return {
      version: '1.0.0',
      symbol,
      timeframe: initialConfig?.timeframe || '1h',
      theme,
      indicators,
      annotations,
    };
  }, [symbol, theme, indicators, annotations, initialConfig?.timeframe]);

  // Notificar cambios de configuración
  useEffect(() => {
    if (onConfigChange) {
      onConfigChange(getCurrentConfig());
    }
  }, [getCurrentConfig, onConfigChange]);

  // Handlers
  const handleFileLoad = useCallback(async (file: File) => {
    dataLoadedRef.current = false;
    setDataOffset(0); // Resetear offset para nuevos datos
    await loadCSV(file);
    const name = file.name.replace('.csv', '').toUpperCase();
    setSymbol(name);
  }, [loadCSV]);

  const handleIndicatorAdd = useCallback((type: IndicatorType) => {
    setModalIndicatorType(type);
    setEditingIndicator(null);
    setModalOpen(true);
  }, []);

  const handleIndicatorSave = useCallback((config: Omit<IndicatorConfig, 'id'>) => {
    if (editingIndicator) {
      // Editar indicador existente
      setIndicators((prev) =>
        prev.map((ind) =>
          ind.id === editingIndicator.id ? { ...ind, ...config } : ind
        )
      );
      // Si es EMA/SMA, eliminar la línea anterior para que se redibuje
      if (config.type === 'ema' || config.type === 'sma') {
        chartRef.current?.removeLine(editingIndicator.id);
      }
    } else {
      // Nuevo indicador
      const newIndicator: IndicatorConfig = {
        ...config,
        id: uuidv4(),
      };
      setIndicators((prev) => [...prev, newIndicator]);
    }
  }, [editingIndicator]);

  const handleIndicatorEdit = useCallback((indicator: IndicatorConfig) => {
    setModalIndicatorType(indicator.type);
    setEditingIndicator(indicator);
    setModalOpen(true);
  }, []);

  const handleIndicatorRemove = useCallback((id: string) => {
    const indicator = indicators.find((ind) => ind.id === id);
    if (indicator) {
      // Simple line indicators
      if (['ema', 'sma', 'vwma', 'vwap', 'parabolicSar', 'supertrend'].includes(indicator.type)) {
        chartRef.current?.removeLine(id);
      }
      // 3-line channel indicators (Bollinger, Keltner, Donchian)
      else if (['bollinger', 'keltnerChannels', 'donchianChannels'].includes(indicator.type)) {
        chartRef.current?.removeLine(`${id}-upper`);
        chartRef.current?.removeLine(`${id}-middle`);
        chartRef.current?.removeLine(`${id}-lower`);
      }
      // Ichimoku - 5 lines
      else if (indicator.type === 'ichimoku') {
        chartRef.current?.removeLine(`${id}-tenkan`);
        chartRef.current?.removeLine(`${id}-kijun`);
        chartRef.current?.removeLine(`${id}-senkouA`);
        chartRef.current?.removeLine(`${id}-senkouB`);
        chartRef.current?.removeLine(`${id}-chikou`);
      }
      // Pivot Points - 7 lines
      else if (indicator.type === 'pivotPoints') {
        chartRef.current?.removeLine(`${id}-pivot`);
        chartRef.current?.removeLine(`${id}-r1`);
        chartRef.current?.removeLine(`${id}-r2`);
        chartRef.current?.removeLine(`${id}-r3`);
        chartRef.current?.removeLine(`${id}-s1`);
        chartRef.current?.removeLine(`${id}-s2`);
        chartRef.current?.removeLine(`${id}-s3`);
      }
      // RSI uses dedicated method
      else if (indicator.type === 'rsi') {
        chartRef.current?.removeRSI();
      }
      // Generic oscillators (including ML probability indicators)
      else if (['stochastic', 'williamsR', 'adx', 'cmf', 'mfi', 'obv', 'probMinimo', 'probMaximo'].includes(indicator.type)) {
        chartRef.current?.removeOscillator(id);
      }
    }
    setIndicators((prev) => prev.filter((ind) => ind.id !== id));
  }, [indicators]);

  const handleIndicatorToggleVisibility = useCallback((id: string) => {
    setIndicators((prev) =>
      prev.map((ind) =>
        ind.id === id ? { ...ind, visible: !ind.visible } : ind
      )
    );
  }, []);

  const handleZoomIn = useCallback(() => {
    chartRef.current?.zoomIn();
  }, []);

  const handleZoomOut = useCallback(() => {
    chartRef.current?.zoomOut();
  }, []);

  const handleFitContent = useCallback(() => {
    chartRef.current?.fitContent();
  }, []);

  const handleVisibleLogicalRangeChange = useCallback((range: LogicalRange) => {
    // Marcar que el cambio viene del chart principal
    isMainChartRangeChangeRef.current = true;
    setVisibleLogicalRange(range);

    // Solo actualizar ventana de datos si NO estamos cargando datos
    // (updateWindowOffset puede causar loops si se llama durante la carga)
    if (!isLoadingDataRef.current) {
      updateWindowOffset(range);
    }

    // Reset flag después de un pequeño delay
    setTimeout(() => {
      isMainChartRangeChangeRef.current = false;
    }, 50);
  }, [updateWindowOffset]);

  // Handler para cambios de rango de TIEMPO desde el chart principal
  const handleVisibleRangeChange = useCallback((from: Time, to: Time) => {
    setVisibleTimeRange({ from, to });
  }, []);

  // Handler para cambios de rango de TIEMPO desde paneles de indicadores (RSI, MACD)
  const handleIndicatorTimeRangeChange = useCallback((range: { from: Time; to: Time } | null) => {
    if (!range) return;
    setVisibleTimeRange(range);
    // Sincronizar el chart principal usando tiempo
    if (chartRef.current) {
      chartRef.current.setVisibleRange(range.from, range.to);
    }
  }, []);

  // Ref para trackear si existe la línea de preview
  const previewLineExistsRef = useRef(false);

  const handleCrosshairMove = useCallback((data: OHLCVCrosshairData | null) => {
    // Prevenir recursión infinita - verificar ANTES de cualquier setState
    if (isUpdatingPreviewRef.current || isLoadingDataRef.current) {
      return;
    }

    // Evitar actualizaciones innecesarias comparando con el valor anterior
    const prev = crosshairDataRef.current;
    const isEqual = prev === data || (
      prev !== null && data !== null &&
      prev.time === data.time &&
      prev.price === data.price &&
      prev.open === data.open &&
      prev.high === data.high &&
      prev.low === data.low &&
      prev.close === data.close
    );

    crosshairDataRef.current = data; // Actualizar ref (no causa re-render)

    // Solo actualizar estado si los datos realmente cambiaron
    if (!isEqual) {
      setCrosshairData(data);
    }

    // Preview de línea de tendencia mientras se dibuja
    if (pendingPoint && activeTool === 'diagonal' && data && chartRef.current) {
      const t1 = pendingPoint.time as number;
      const t2 = data.time as number;

      // No dibujar si es el mismo timestamp
      if (t1 === t2) {
        return;
      }

      const previewData = t1 < t2
        ? [
            { time: pendingPoint.time, value: pendingPoint.price },
            { time: data.time, value: data.price },
          ]
        : [
            { time: data.time, value: data.price },
            { time: pendingPoint.time, value: pendingPoint.price },
          ];

      isUpdatingPreviewRef.current = true;
      chartRef.current.setLineData('preview-trend', previewData, '#FFEB3B80', 1);
      previewLineExistsRef.current = true;
      isUpdatingPreviewRef.current = false;
    } else if (chartRef.current && !pendingPoint && previewLineExistsRef.current) {
      // Limpiar preview solo si existe
      isUpdatingPreviewRef.current = true;
      chartRef.current.removeLine('preview-trend');
      previewLineExistsRef.current = false;
      isUpdatingPreviewRef.current = false;
    }
  }, [pendingPoint, activeTool]);

  const handleChartClick = useCallback((time: Time, price: number) => {
    const point = { time, price };

    switch (activeTool) {
      case 'horizontal':
        addLine('horizontal', point);
        break;

      case 'vertical': {
        // Evitar duplicados: verificar si ya existe una línea vertical en este timestamp
        const existingVertical = annotations.lines.find(
          (line) => line.type === 'vertical' && line.startPoint.time === time
        );
        if (!existingVertical) {
          addLine('vertical', point);
        }
        break;
      }

      case 'diagonal':
      case 'rectangle':
        // Two-click tools: first click sets start, second sets end
        if (pendingPoint) {
          const t1 = pendingPoint.time as number;
          const t2 = time as number;

          // No permitir mismo timestamp
          if (t1 === t2) {
            return;
          }

          if (activeTool === 'diagonal') {
            addLine('diagonal', pendingPoint, point);
            // Limpiar línea de preview
            chartRef.current?.removeLine('preview-trend');
          } else {
            addRectangle(pendingPoint, point);
          }
          setPendingPoint(null);
        } else {
          setPendingPoint(point);
        }
        break;

      case 'marker':
        addMarker(time, price);
        break;

      case 'text':
        const text = window.prompt('Ingresa el texto:');
        if (text) {
          addText(time, price, text);
        }
        break;

      case 'select': {
        // Detectar si el click está cerca de una anotación (línea diagonal o marcador)
        if (!chartRef.current) {
          selectAnnotation(null);
          break;
        }

        const clickX = chartRef.current.timeToCoordinate(time);
        const clickY = chartRef.current.priceToCoordinate(price);

        if (clickX === null || clickY === null) {
          selectAnnotation(null);
          break;
        }

        const threshold = 15; // píxeles de tolerancia
        let foundAnnotation: string | null = null;

        // Primero buscar marcadores cercanos al click (tienen prioridad por ser más pequeños)
        for (const marker of annotations.markers) {
          const markerTimeNum = Number(marker.time);
          // Buscar la vela correspondiente para obtener el precio del marcador
          const markerCandle = sortedCandleData.find((c) => Number(c.time) === markerTimeNum);
          if (!markerCandle) continue;

          const markerX = chartRef.current.timeToCoordinate(marker.time);
          // Calcular Y aproximado basado en la posición del marcador
          const markerPrice = marker.tradeType === 'entry' ? markerCandle.low : markerCandle.high;
          const markerY = chartRef.current.priceToCoordinate(markerPrice);

          if (markerX === null || markerY === null) continue;

          // Verificar distancia al marcador (tolerancia más amplia en Y porque el marcador está offset)
          const distX = Math.abs(clickX - markerX);
          const distY = Math.abs(clickY - markerY);
          if (distX < threshold && distY < threshold * 2) {
            foundAnnotation = marker.id;
            break;
          }
        }

        // Si no encontró marcador, buscar líneas diagonales cercanas
        if (!foundAnnotation) {
          const diagonalLines = annotations.lines.filter((l) => l.type === 'diagonal' && l.endPoint);

          for (const line of diagonalLines) {
            if (!line.endPoint) continue;

            const startX = chartRef.current.timeToCoordinate(line.startPoint.time);
            const startY = chartRef.current.priceToCoordinate(line.startPoint.price);
            const endX = chartRef.current.timeToCoordinate(line.endPoint.time);
            const endY = chartRef.current.priceToCoordinate(line.endPoint.price);

            if (startX === null || startY === null || endX === null || endY === null) continue;

            // Calcular distancia del punto al segmento de línea
            const dx = endX - startX;
            const dy = endY - startY;
            const lengthSq = dx * dx + dy * dy;

            if (lengthSq === 0) {
              const dist = Math.sqrt((clickX - startX) ** 2 + (clickY - startY) ** 2);
              if (dist < threshold) {
                foundAnnotation = line.id;
                break;
              }
            } else {
              let t = ((clickX - startX) * dx + (clickY - startY) * dy) / lengthSq;
              t = Math.max(0, Math.min(1, t));

              const projX = startX + t * dx;
              const projY = startY + t * dy;
              const dist = Math.sqrt((clickX - projX) ** 2 + (clickY - projY) ** 2);

              if (dist < threshold) {
                foundAnnotation = line.id;
                break;
              }
            }
          }
        }

        selectAnnotation(foundAnnotation);
        break;
      }

      case 'entry':
      case 'exit': {
        // Encontrar la vela en el timestamp clickeado
        // Nota: time puede ser un número o string, sortedCandleData.time también
        const timeAsNum = Number(time);
        const candle = sortedCandleData.find((c) => Number(c.time) === timeAsNum);

        if (candle) {
          addTradeMarker(time, candle.low, candle.high, activeTool as 'entry' | 'exit');
        } else {
          // Si no encuentra coincidencia exacta, buscar la vela más cercana
          let closest = sortedCandleData[0];
          let minDiff = Math.abs(Number(closest?.time) - timeAsNum);
          for (const c of sortedCandleData) {
            const diff = Math.abs(Number(c.time) - timeAsNum);
            if (diff < minDiff) {
              minDiff = diff;
              closest = c;
            }
          }
          if (closest) {
            addTradeMarker(closest.time, closest.low, closest.high, activeTool as 'entry' | 'exit');
          }
        }
        break;
      }
    }
  }, [activeTool, pendingPoint, addLine, addMarker, addTradeMarker, addRectangle, addText, setPendingPoint, selectAnnotation, annotations.lines, annotations.markers, sortedCandleData]);

  // Formatear números
  const formatPrice = (price: number) => {
    if (price >= 1000) return price.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return price.toFixed(price < 1 ? 6 : 2);
  };

  const formatVolume = (volume: number) => {
    if (volume >= 1e9) return (volume / 1e9).toFixed(2) + 'B';
    if (volume >= 1e6) return (volume / 1e6).toFixed(2) + 'M';
    if (volume >= 1e3) return (volume / 1e3).toFixed(2) + 'K';
    return volume.toFixed(2);
  };

  // Obtener datos de indicadores para paneles (osciladores ahora están integrados en el chart principal)
  const macdData = calculatedIndicators.find((ind) => ind.type === 'macd' && indicators.find((i) => i.id === ind.id)?.visible);
  const volumeIndicatorData = calculatedIndicators.find((ind) => ind.type === 'volume' && indicators.find((i) => i.id === ind.id)?.visible);

  // Obtener anotación seleccionada para el editor (primera seleccionada)
  const getSelectedAnnotation = useCallback((): LineAnnotation | MarkerAnnotation | TextAnnotation | null => {
    if (selectedIds.length === 0) return null;

    const firstSelectedId = selectedIds[0];
    const lines = annotations.lines || [];
    const markers = annotations.markers || [];
    const texts = annotations.texts || [];

    const line = lines.find((l) => l.id === firstSelectedId);
    if (line) return line;

    const marker = markers.find((m) => m.id === firstSelectedId);
    if (marker) return marker;

    const text = texts.find((t) => t.id === firstSelectedId);
    if (text) return text;

    return null;
  }, [selectedIds, annotations]);

  const handleAnnotationUpdate = useCallback((id: string, updates: Partial<LineAnnotation | MarkerAnnotation | TextAnnotation>) => {
    const lines = annotations.lines || [];
    const markers = annotations.markers || [];
    const texts = annotations.texts || [];

    // Determine which type of annotation to update
    if (lines.some((l) => l.id === id)) {
      updateLine(id, updates as Partial<LineAnnotation>);
    } else if (markers.some((m) => m.id === id)) {
      updateMarker(id, updates as Partial<MarkerAnnotation>);
    } else if (texts.some((t) => t.id === id)) {
      updateText(id, updates as Partial<TextAnnotation>);
    }
  }, [annotations, updateLine, updateMarker, updateText]);

  // Abrir editor de anotaciones (double-click)
  const handleAnnotationEdit = useCallback((id: string) => {
    selectAnnotation(id);
    setShowAnnotationEditor(true);
  }, [selectAnnotation]);

  // Renombrar anotación
  const handleAnnotationRename = useCallback((id: string, newLabel: string) => {
    handleAnnotationUpdate(id, { label: newLabel });
  }, [handleAnnotationUpdate]);

  // Exportar OHLCV con marcadores
  const handleExportOHLCV = useCallback(() => {
    if (data.length === 0) return;

    // Generar nombre de archivo con fecha actual
    const now = new Date();
    const dateStr = now.toISOString().split('T')[0];
    const timeframe = initialConfig?.timeframe || '1h';
    const filename = `${symbol || 'data'}_${timeframe}_${dateStr}_with_markers.csv`;

    // Filtrar solo marcadores de trade (entry/exit)
    const tradeMarkers = annotations.markers.filter((m) => m.tradeType);

    exportOHLCVWithMarkersAsCSV(data, tradeMarkers, filename);
  }, [data, symbol, initialConfig?.timeframe, annotations.markers]);

  return (
    <div className={`${styles.container} ${className || ''}`} data-theme={theme}>
      <ChartToolbar
        symbol={symbol}
        onFileLoad={handleFileLoad}
        onIndicatorAdd={handleIndicatorAdd}
        onZoomIn={handleZoomIn}
        onZoomOut={handleZoomOut}
        onFitContent={handleFitContent}
        onExportOHLCV={handleExportOHLCV}
        theme={theme}
        onThemeChange={setTheme}
        onToggleTrades={() => setShowTradeOverlay(!showTradeOverlay)}
        tradesActive={showTradeOverlay}
        tradesCount={trades.length}
      />

      <ActiveIndicatorsList
        indicators={indicators}
        onEdit={handleIndicatorEdit}
        onRemove={handleIndicatorRemove}
        onToggleVisibility={handleIndicatorToggleVisibility}
      />

      <div className={styles.chartArea}>
        <div className={styles.sideToolbar}>
          <AnnotationToolbar
            activeTool={activeTool}
            onToolChange={setActiveTool}
            onClear={clearAnnotations}
            onDeleteSelected={removeSelected}
            hasSelection={selectedIds.length > 0}
          />
          {pendingPoint && (
            <div className={styles.pendingHint}>
              Click para completar
            </div>
          )}
          <AnnotationsList
            annotations={annotations}
            selectedIds={selectedIds}
            onSelect={selectAnnotation}
            onToggleSelect={toggleSelection}
            onRemove={removeAnnotation}
            onEdit={handleAnnotationEdit}
            onRename={handleAnnotationRename}
          />
        </div>

        <div className={styles.chartsContainer}>
          {/* OHLCV Display */}
          {crosshairData && (
            <div className={styles.ohlcvDisplay}>
              <span className={styles.ohlcvItem}>
                <span className={styles.ohlcvLabel}>O</span>
                <span className={styles.ohlcvValue}>{formatPrice(crosshairData.open)}</span>
              </span>
              <span className={styles.ohlcvItem}>
                <span className={styles.ohlcvLabel}>H</span>
                <span className={styles.ohlcvValue} data-positive={crosshairData.high > crosshairData.open}>{formatPrice(crosshairData.high)}</span>
              </span>
              <span className={styles.ohlcvItem}>
                <span className={styles.ohlcvLabel}>L</span>
                <span className={styles.ohlcvValue} data-negative={crosshairData.low < crosshairData.open}>{formatPrice(crosshairData.low)}</span>
              </span>
              <span className={styles.ohlcvItem}>
                <span className={styles.ohlcvLabel}>C</span>
                <span className={styles.ohlcvValue} data-positive={crosshairData.close > crosshairData.open} data-negative={crosshairData.close < crosshairData.open}>
                  {formatPrice(crosshairData.close)}
                </span>
              </span>
              {crosshairData.volume !== undefined && (
                <span className={styles.ohlcvItem}>
                  <span className={styles.ohlcvLabel}>Vol</span>
                  <span className={styles.ohlcvValue}>{formatVolume(crosshairData.volume)}</span>
                </span>
              )}
            </div>
          )}

          {isLoading && (
            <div className={styles.loading}>Cargando datos...</div>
          )}

          {error && (
            <div className={styles.error}>{error}</div>
          )}

          {!isLoading && !error && candleData.length === 0 && (
            <div className={styles.placeholder}>
              Carga un archivo CSV con datos OHLCV para comenzar
            </div>
          )}

          <div className={styles.mainChart}>
            <CandlestickChart
              ref={chartRef}
              theme={themeColors}
              showVolume={hasVolume && !!volumeIndicatorData}
              onCrosshairMove={handleCrosshairMove}
              onVisibleLogicalRangeChange={handleVisibleLogicalRangeChange}
              onVisibleRangeChange={handleVisibleRangeChange}
              onClick={handleChartClick}
            />
            {/* SVG Overlay para líneas de tendencia - se extienden hasta los bordes */}
            {trendLinePositions.length > 0 && (
              <svg className={styles.trendLinesOverlay}>
                {trendLinePositions.map((line) => {
                  // Verificar si esta línea es del trade seleccionado
                  const isSelectedTrade = selectedTradeId !== null &&
                    selectedTradeId !== undefined &&
                    line.id.startsWith(`trade-${selectedTradeId}-`);

                  return (
                    <g key={line.id}>
                      {/* Glow effect para trade seleccionado */}
                      {isSelectedTrade && (
                        <line
                          x1={line.x1}
                          y1={line.y1}
                          x2={line.x2}
                          y2={line.y2}
                          stroke="#FFD700"
                          strokeWidth={line.lineWidth + 6}
                          strokeOpacity={0.4}
                          className={styles.trendLine}
                        />
                      )}
                      <line
                        x1={line.x1}
                        y1={line.y1}
                        x2={line.x2}
                        y2={line.y2}
                        stroke={isSelectedTrade ? '#FFD700' : line.color}
                        strokeWidth={isSelectedTrade ? line.lineWidth + 2 : line.lineWidth}
                        className={styles.trendLine}
                        onClick={(e) => {
                          e.stopPropagation();
                          if (activeTool === 'select') {
                            if (e.ctrlKey || e.metaKey) {
                              toggleSelection(line.id);
                            } else {
                              selectAnnotation(line.id);
                            }
                          }
                        }}
                      />
                    </g>
                  );
                })}
              </svg>
            )}

            {/* SVG Overlay para rectángulos y preview */}
            {(rectanglePositions.length > 0 || rectanglePreview) && (
              <svg className={styles.trendLinesOverlay}>
                {rectanglePositions.map((rect) => {
                  // Verificar si este rectángulo es del trade seleccionado
                  const isSelectedTrade = selectedTradeId !== null &&
                    selectedTradeId !== undefined &&
                    rect.id.startsWith(`trade-${selectedTradeId}-`);

                  return (
                    <g key={rect.id}>
                      {/* Borde de highlight para trade seleccionado */}
                      {isSelectedTrade && (
                        <rect
                          x={rect.x - 2}
                          y={rect.y - 2}
                          width={rect.width + 4}
                          height={rect.height + 4}
                          stroke="#FFD700"
                          strokeWidth={3}
                          fill="none"
                          strokeDasharray="8,4"
                          className={styles.rectangle}
                        />
                      )}
                      <rect
                        x={rect.x}
                        y={rect.y}
                        width={rect.width}
                        height={rect.height}
                        stroke={isSelectedTrade ? '#FFD700' : rect.color}
                        strokeWidth={isSelectedTrade ? 2 : rect.lineWidth}
                        fill={isSelectedTrade ? 'rgba(255, 215, 0, 0.2)' : rect.fillColor}
                        className={styles.rectangle}
                        style={{ pointerEvents: activeTool === 'select' ? 'auto' : 'none' }}
                        onClick={(e) => {
                          e.stopPropagation();
                          if (e.ctrlKey || e.metaKey) {
                            toggleSelection(rect.id);
                          } else {
                            selectAnnotation(rect.id);
                          }
                        }}
                      />
                    </g>
                  );
                })}
                {/* Preview del rectángulo mientras se crea */}
                {rectanglePreview && (
                  <rect
                    x={rectanglePreview.x}
                    y={rectanglePreview.y}
                    width={rectanglePreview.width}
                    height={rectanglePreview.height}
                    stroke="#2196F3"
                    strokeWidth={1}
                    strokeDasharray="5,5"
                    fill="rgba(33, 150, 243, 0.15)"
                    pointerEvents="none"
                  />
                )}
              </svg>
            )}

            {/* Overlay para líneas horizontales - solo en el chart principal */}
            {horizontalLinePositions.length > 0 && (
              <div className={styles.horizontalLinesOverlay}>
                {horizontalLinePositions.map((line) => (
                  <div
                    key={line.id}
                    className={styles.horizontalLine}
                    data-dragging={dragState.isDragging && dragState.draggedId === line.id}
                    style={{
                      top: `${line.y}px`,
                    }}
                    onClick={(e) => {
                      e.stopPropagation();
                      if (e.ctrlKey || e.metaKey) {
                        toggleSelection(line.id);
                      } else {
                        selectAnnotation(line.id);
                      }
                    }}
                    onMouseDown={(e) => {
                      if (activeTool !== 'select') return;
                      e.preventDefault();
                      e.stopPropagation();
                      if (!(e.ctrlKey || e.metaKey)) {
                        selectAnnotation(line.id);
                      }
                      setDragState({
                        isDragging: true,
                        draggedId: line.id,
                        dragType: 'horizontal',
                        initialPoint: crosshairData ? { time: crosshairData.time, price: crosshairData.price } : null,
                      });
                    }}
                  />
                ))}
              </div>
            )}

            {/* Handles para líneas diagonales seleccionadas */}
            {diagonalHandles && diagonalHandles.map((handle) => {
              const selectedLine = annotations.lines.find((l) => l.id === handle.lineId);
              if (!selectedLine || !selectedLine.endPoint) return null;

              return (
                <div key={handle.lineId} className={styles.diagonalHandlesOverlay}>
                  {/* Handle del punto de inicio */}
                  <div
                    className={styles.diagonalHandle}
                    style={{
                      left: `${handle.startX - 6}px`,
                      top: `${handle.startY - 6}px`,
                    }}
                    onMouseDown={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      setDragState({
                        isDragging: true,
                        draggedId: handle.lineId,
                        dragType: 'diagonal-start',
                        initialPoint: { time: selectedLine.startPoint.time, price: selectedLine.startPoint.price },
                      });
                    }}
                  />
                  {/* Handle del punto final */}
                  <div
                    className={styles.diagonalHandle}
                    style={{
                      left: `${handle.endX - 6}px`,
                      top: `${handle.endY - 6}px`,
                    }}
                    onMouseDown={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      setDragState({
                        isDragging: true,
                        draggedId: handle.lineId,
                        dragType: 'diagonal-end',
                        initialPoint: { time: selectedLine.endPoint!.time, price: selectedLine.endPoint!.price },
                      });
                    }}
                  />
                  {/* Área central para mover todo el cuerpo */}
                  <div
                    className={styles.diagonalBody}
                    style={{
                      left: `${Math.min(handle.startX, handle.endX)}px`,
                      top: `${Math.min(handle.startY, handle.endY)}px`,
                      width: `${Math.abs(handle.endX - handle.startX)}px`,
                      height: `${Math.abs(handle.endY - handle.startY)}px`,
                    }}
                    onMouseDown={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      // Calcular delta entre start y end para mantener la forma
                      const timeDelta = (selectedLine.endPoint!.time as number) - (selectedLine.startPoint.time as number);
                      const priceDelta = selectedLine.endPoint!.price - selectedLine.startPoint.price;
                      setDragState({
                        isDragging: true,
                        draggedId: handle.lineId,
                        dragType: 'diagonal-body',
                        initialPoint: { time: selectedLine.startPoint.time, price: selectedLine.startPoint.price },
                        startToEndDelta: { timeDelta, priceDelta },
                      });
                    }}
                  />
                </div>
              );
            })}

            {/* Handles para rectángulos seleccionados */}
            {rectangleHandles && rectangleHandles.map((handle) => {
              const selectedRect = annotations.rectangles.find((r) => r.id === handle.rectId);
              if (!selectedRect) return null;

              return (
                <div key={handle.rectId} className={styles.diagonalHandlesOverlay}>
                  {/* Área central para mover todo el rectángulo */}
                  <div
                    className={styles.diagonalBody}
                    style={{
                      left: `${handle.tlX}px`,
                      top: `${handle.tlY}px`,
                      width: `${handle.brX - handle.tlX}px`,
                      height: `${handle.brY - handle.tlY}px`,
                    }}
                    onMouseDown={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      const timeDelta = (selectedRect.endPoint.time as number) - (selectedRect.startPoint.time as number);
                      const priceDelta = selectedRect.endPoint.price - selectedRect.startPoint.price;
                      setDragState({
                        isDragging: true,
                        draggedId: handle.rectId,
                        dragType: 'rect-body',
                        initialPoint: { time: selectedRect.startPoint.time, price: selectedRect.startPoint.price },
                        startToEndDelta: { timeDelta, priceDelta },
                      });
                    }}
                  />
                  {/* Handle top-left */}
                  <div
                    className={styles.diagonalHandle}
                    style={{ left: `${handle.tlX - 6}px`, top: `${handle.tlY - 6}px` }}
                    onMouseDown={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      setDragState({
                        isDragging: true,
                        draggedId: handle.rectId,
                        dragType: 'rect-tl',
                        initialPoint: { time: selectedRect.startPoint.time, price: selectedRect.startPoint.price },
                      });
                    }}
                  />
                  {/* Handle top-right */}
                  <div
                    className={styles.diagonalHandle}
                    style={{ left: `${handle.trX - 6}px`, top: `${handle.trY - 6}px` }}
                    onMouseDown={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      setDragState({
                        isDragging: true,
                        draggedId: handle.rectId,
                        dragType: 'rect-tr',
                        initialPoint: { time: selectedRect.endPoint.time, price: selectedRect.startPoint.price },
                      });
                    }}
                  />
                  {/* Handle bottom-left */}
                  <div
                    className={styles.diagonalHandle}
                    style={{ left: `${handle.blX - 6}px`, top: `${handle.blY - 6}px` }}
                    onMouseDown={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      setDragState({
                        isDragging: true,
                        draggedId: handle.rectId,
                        dragType: 'rect-bl',
                        initialPoint: { time: selectedRect.startPoint.time, price: selectedRect.endPoint.price },
                      });
                    }}
                  />
                  {/* Handle bottom-right */}
                  <div
                    className={styles.diagonalHandle}
                    style={{ left: `${handle.brX - 6}px`, top: `${handle.brY - 6}px` }}
                    onMouseDown={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      setDragState({
                        isDragging: true,
                        draggedId: handle.rectId,
                        dragType: 'rect-br',
                        initialPoint: { time: selectedRect.endPoint.time, price: selectedRect.endPoint.price },
                      });
                    }}
                  />
                </div>
              );
            })}
          </div>

          {/* RSI ahora está integrado en el chart principal - comparte el mismo time scale */}

          {/* Volumen ahora está integrado en el chart principal */}

          {macdData && (
            <MACDPanel
              data={macdData.data as MACDResult[]}
              theme={themeColors}
              visibleTimeRange={visibleTimeRange}
              onVisibleTimeRangeChange={handleIndicatorTimeRangeChange}
            />
          )}

          {/* ML Probability indicators now rendered as overlay on main chart */}

          {/* Loading indicator for ML indicators */}
          {mlLoading && (
            <div className={styles.mlLoadingIndicator}>
              Loading ML indicators...
            </div>
          )}

          {/* Overlay para líneas verticales - atraviesa todo el área de gráficos */}
          {verticalLinePositions.length > 0 && (
            <div className={styles.verticalLinesOverlay}>
              {verticalLinePositions.map((line) => (
                <div
                  key={line.id}
                  className={styles.verticalLine}
                  data-dragging={dragState.isDragging && dragState.draggedId === line.id}
                  style={{
                    left: `${line.x}px`,
                    borderLeftWidth: `${line.lineWidth}px`,
                    borderLeftColor: line.color || '#FFEB3B',
                    borderLeftStyle: line.lineStyle === 'dashed' ? 'dashed' : line.lineStyle === 'dotted' ? 'dotted' : 'solid',
                  }}
                  onClick={(e) => {
                    e.stopPropagation();
                    if (e.ctrlKey || e.metaKey) {
                      toggleSelection(line.id);
                    } else {
                      selectAnnotation(line.id);
                    }
                  }}
                  onMouseDown={(e) => {
                    if (activeTool !== 'select') return;
                    e.preventDefault();
                    e.stopPropagation();
                    if (!(e.ctrlKey || e.metaKey)) {
                      selectAnnotation(line.id);
                    }
                    setDragState({
                      isDragging: true,
                      draggedId: line.id,
                      dragType: 'vertical',
                      initialPoint: crosshairData ? { time: crosshairData.time, price: crosshairData.price } : null,
                    });
                  }}
                />
              ))}
            </div>
          )}

          {showAnnotationEditor && selectedIds.length > 0 && (
            <AnnotationEditor
              annotation={getSelectedAnnotation()}
              onUpdate={handleAnnotationUpdate}
              onClose={() => {
                setShowAnnotationEditor(false);
                selectAnnotation(null);
              }}
            />
          )}

          {/* Train/Test Split Overlay - posicionado según datos reales */}
          {trainTestOverlayPosition && trainTestOverlayPosition.splitX !== null && (
            <div className={styles.trainTestOverlay}>
              {/* Area de entrenamiento (desde inicio de datos hasta split) */}
              <div
                className={styles.trainArea}
                style={{
                  left: trainTestOverlayPosition.dataStartX !== null
                    ? `${Math.max(0, trainTestOverlayPosition.dataStartX)}px`
                    : '0',
                  width: trainTestOverlayPosition.dataStartX !== null
                    ? `${Math.max(0, trainTestOverlayPosition.splitX - trainTestOverlayPosition.dataStartX)}px`
                    : `${trainTestOverlayPosition.splitX}px`,
                }}
              >
                <span className={styles.trainLabel}>TRAIN ({trainTestSplit}%)</span>
              </div>
              {/* Area de prueba (desde split hasta fin de datos) */}
              <div
                className={styles.testArea}
                style={{
                  left: `${trainTestOverlayPosition.splitX}px`,
                  width: trainTestOverlayPosition.dataEndX !== null
                    ? `${Math.max(0, trainTestOverlayPosition.dataEndX - trainTestOverlayPosition.splitX)}px`
                    : 'auto',
                  right: trainTestOverlayPosition.dataEndX === null ? '0' : 'auto',
                }}
              >
                <span className={styles.testLabel}>TEST ({100 - (trainTestSplit ?? 0)}%)</span>
              </div>
            </div>
          )}
        </div>
      </div>

      <IndicatorConfigModal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        onSave={handleIndicatorSave}
        indicatorType={modalIndicatorType}
        editingIndicator={editingIndicator}
      />

      {/* Trade Overlay - Visualización de trades de Trad-loop */}
      <TradeOverlay
        isVisible={showTradeOverlay}
        trades={trades}
        stats={tradeStats}
        performance={performance}
        displayOptions={tradeDisplayOptions}
        isLoading={tradesLoading}
        error={tradesError}
        strategies={strategies}
        selectedStrategy={selectedStrategy}
        apiBaseUrl={apiBaseUrl}
        onDisplayOptionsChange={setTradeDisplayOptions}
        onClose={() => setShowTradeOverlay(false)}
        onFetchTrades={handleFetchTrades}
        onFetchStrategies={fetchStrategies}
        onClearTrades={handleClearTrades}
      />
    </div>
  );
});
