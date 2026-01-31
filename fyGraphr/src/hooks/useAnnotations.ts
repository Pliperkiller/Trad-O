import { useState, useCallback } from 'react';
import { v4 as uuidv4 } from 'uuid';
import type { Time } from 'lightweight-charts';
import type {
  LineAnnotation,
  TextAnnotation,
  MarkerAnnotation,
  RectangleAnnotation,
  Annotations,
  LineType,
  AnnotationTool,
  MarkerShape,
  TradeMarkerType,
} from '../types';
import { ENTRY_MARKER_STYLE, EXIT_MARKER_STYLE } from '../types';

interface UseAnnotationsResult {
  annotations: Annotations;
  activeTool: AnnotationTool;
  selectedIds: string[];
  pendingPoint: { time: Time; price: number } | null;
  setActiveTool: (tool: AnnotationTool) => void;
  addLine: (type: LineType, startPoint: { time: Time; price: number }, endPoint?: { time: Time; price: number }) => string;
  updateLine: (id: string, updates: Partial<LineAnnotation>) => void;
  removeLine: (id: string) => void;
  addMarker: (time: Time, price: number, shape?: MarkerShape) => string;
  addTradeMarker: (time: Time, candleLow: number, candleHigh: number, type: TradeMarkerType) => string;
  updateMarker: (id: string, updates: Partial<MarkerAnnotation>) => void;
  removeMarker: (id: string) => void;
  addRectangle: (startPoint: { time: Time; price: number }, endPoint: { time: Time; price: number }) => string;
  updateRectangle: (id: string, updates: Partial<RectangleAnnotation>) => void;
  removeRectangle: (id: string) => void;
  addText: (time: Time, price: number, text: string) => string;
  updateText: (id: string, updates: Partial<TextAnnotation>) => void;
  removeText: (id: string) => void;
  selectAnnotation: (id: string | null, addToSelection?: boolean) => void;
  toggleSelection: (id: string) => void;
  clearSelection: () => void;
  removeSelected: () => void;
  removeAnnotation: (id: string) => void;
  setPendingPoint: (point: { time: Time; price: number } | null) => void;
  clearAll: () => void;
  setAnnotations: (annotations: Annotations) => void;
}

const defaultLineStyle = {
  color: '#FFEB3B',
  lineWidth: 2,
  lineStyle: 'solid' as const,
};

const defaultMarkerStyle = {
  shape: 'arrowUp' as const,
  color: '#4CAF50',
  size: 2,
};

const defaultRectangleStyle = {
  color: '#2196F3',
  fillColor: 'rgba(33, 150, 243, 0.2)',
  lineWidth: 1,
};

const defaultTextStyle = {
  fontSize: 12,
  color: '#FFFFFF',
  backgroundColor: '#333333',
};

export function useAnnotations(initialAnnotations?: Annotations): UseAnnotationsResult {
  const [annotations, setAnnotationsInternal] = useState<Annotations>(
    initialAnnotations || { lines: [], markers: [], rectangles: [], texts: [] }
  );
  const [activeTool, setActiveTool] = useState<AnnotationTool>('select');
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [pendingPoint, setPendingPoint] = useState<{ time: Time; price: number } | null>(null);

  const addLine = useCallback(
    (
      type: LineType,
      startPoint: { time: Time; price: number },
      endPoint?: { time: Time; price: number }
    ) => {
      const id = uuidv4();
      const newLine: LineAnnotation = {
        id,
        type,
        startPoint,
        endPoint,
        ...defaultLineStyle,
      };

      setAnnotationsInternal((prev) => ({
        ...prev,
        lines: [...prev.lines, newLine],
      }));

      return id;
    },
    []
  );

  const updateLine = useCallback((id: string, updates: Partial<LineAnnotation>) => {
    setAnnotationsInternal((prev) => ({
      ...prev,
      lines: prev.lines.map((line) =>
        line.id === id ? { ...line, ...updates } : line
      ),
    }));
  }, []);

  const removeLine = useCallback((id: string) => {
    setAnnotationsInternal((prev) => ({
      ...prev,
      lines: prev.lines.filter((line) => line.id !== id),
    }));
    setSelectedIds((current) => current.filter((sid) => sid !== id));
  }, []);

  const addText = useCallback((time: Time, price: number, text: string) => {
    const id = uuidv4();
    const newText: TextAnnotation = {
      id,
      time,
      price,
      text,
      ...defaultTextStyle,
    };

    setAnnotationsInternal((prev) => ({
      ...prev,
      texts: [...prev.texts, newText],
    }));

    return id;
  }, []);

  const updateText = useCallback((id: string, updates: Partial<TextAnnotation>) => {
    setAnnotationsInternal((prev) => ({
      ...prev,
      texts: prev.texts.map((t) => (t.id === id ? { ...t, ...updates } : t)),
    }));
  }, []);

  const removeText = useCallback((id: string) => {
    setAnnotationsInternal((prev) => ({
      ...prev,
      texts: prev.texts.filter((t) => t.id !== id),
    }));
    setSelectedIds((current) => current.filter((sid) => sid !== id));
  }, []);

  const addMarker = useCallback((time: Time, price: number, shape?: MarkerShape) => {
    const id = uuidv4();
    const newMarker: MarkerAnnotation = {
      id,
      time,
      price,
      ...defaultMarkerStyle,
      ...(shape && { shape }),
    };

    setAnnotationsInternal((prev) => ({
      ...prev,
      markers: [...prev.markers, newMarker],
    }));

    return id;
  }, []);

  const addTradeMarker = useCallback((time: Time, candleLow: number, candleHigh: number, type: TradeMarkerType) => {
    const id = uuidv4();
    // Calcular offset basado en el rango de la vela para posicionar el marcador
    const range = candleHigh - candleLow;
    const offset = Math.max(range * 0.3, (candleHigh + candleLow) / 2 * 0.002); // 0.2% mínimo del precio medio

    const style = type === 'entry' ? ENTRY_MARKER_STYLE : EXIT_MARKER_STYLE;
    const price = type === 'entry' ? candleLow - offset : candleHigh + offset;

    const newMarker: MarkerAnnotation = {
      id,
      time,
      price,
      ...style,
    };

    setAnnotationsInternal((prev) => ({
      ...prev,
      markers: [...prev.markers, newMarker],
    }));

    return id;
  }, []);

  const updateMarker = useCallback((id: string, updates: Partial<MarkerAnnotation>) => {
    setAnnotationsInternal((prev) => ({
      ...prev,
      markers: prev.markers.map((m) => (m.id === id ? { ...m, ...updates } : m)),
    }));
  }, []);

  const removeMarker = useCallback((id: string) => {
    setAnnotationsInternal((prev) => ({
      ...prev,
      markers: prev.markers.filter((m) => m.id !== id),
    }));
    setSelectedIds((current) => current.filter((sid) => sid !== id));
  }, []);

  const addRectangle = useCallback(
    (startPoint: { time: Time; price: number }, endPoint: { time: Time; price: number }) => {
      const id = uuidv4();
      const newRectangle: RectangleAnnotation = {
        id,
        startPoint,
        endPoint,
        ...defaultRectangleStyle,
      };

      setAnnotationsInternal((prev) => ({
        ...prev,
        rectangles: [...prev.rectangles, newRectangle],
      }));

      return id;
    },
    []
  );

  const updateRectangle = useCallback((id: string, updates: Partial<RectangleAnnotation>) => {
    setAnnotationsInternal((prev) => ({
      ...prev,
      rectangles: prev.rectangles.map((r) => (r.id === id ? { ...r, ...updates } : r)),
    }));
  }, []);

  const removeRectangle = useCallback((id: string) => {
    setAnnotationsInternal((prev) => ({
      ...prev,
      rectangles: prev.rectangles.filter((r) => r.id !== id),
    }));
    setSelectedIds((current) => current.filter((sid) => sid !== id));
  }, []);

  const selectAnnotation = useCallback((id: string | null, addToSelection = false) => {
    if (id === null) {
      setSelectedIds([]);
    } else if (addToSelection) {
      setSelectedIds((current) =>
        current.includes(id) ? current : [...current, id]
      );
    } else {
      setSelectedIds([id]);
    }
  }, []);

  const toggleSelection = useCallback((id: string) => {
    setSelectedIds((current) =>
      current.includes(id)
        ? current.filter((sid) => sid !== id)
        : [...current, id]
    );
  }, []);

  const clearSelection = useCallback(() => {
    setSelectedIds([]);
  }, []);

  const removeSelected = useCallback(() => {
    if (selectedIds.length === 0) return;

    setAnnotationsInternal((prev) => ({
      lines: prev.lines.filter((l) => !selectedIds.includes(l.id)),
      markers: prev.markers.filter((m) => !selectedIds.includes(m.id)),
      rectangles: prev.rectangles.filter((r) => !selectedIds.includes(r.id)),
      texts: prev.texts.filter((t) => !selectedIds.includes(t.id)),
    }));
    setSelectedIds([]);
  }, [selectedIds]);

  const removeAnnotation = useCallback((id: string) => {
    setAnnotationsInternal((prev) => ({
      lines: prev.lines.filter((l) => l.id !== id),
      markers: prev.markers.filter((m) => m.id !== id),
      rectangles: prev.rectangles.filter((r) => r.id !== id),
      texts: prev.texts.filter((t) => t.id !== id),
    }));
    setSelectedIds((current) => current.filter((sid) => sid !== id));
  }, []);

  const clearAll = useCallback(() => {
    setAnnotationsInternal({ lines: [], markers: [], rectangles: [], texts: [] });
    setSelectedIds([]);
    setPendingPoint(null);
  }, []);

  const setAnnotations = useCallback((newAnnotations: Annotations) => {
    // Ensure all arrays exist
    setAnnotationsInternal({
      lines: newAnnotations.lines || [],
      markers: newAnnotations.markers || [],
      rectangles: newAnnotations.rectangles || [],
      texts: newAnnotations.texts || [],
    });
  }, []);

  return {
    annotations,
    activeTool,
    selectedIds,
    pendingPoint,
    setActiveTool,
    addLine,
    updateLine,
    removeLine,
    addMarker,
    addTradeMarker,
    updateMarker,
    removeMarker,
    addRectangle,
    updateRectangle,
    removeRectangle,
    addText,
    updateText,
    removeText,
    selectAnnotation,
    toggleSelection,
    clearSelection,
    removeSelected,
    removeAnnotation,
    setPendingPoint,
    clearAll,
    setAnnotations,
  };
}
