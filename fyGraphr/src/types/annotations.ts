import type { Time } from 'lightweight-charts';

export type LineType = 'horizontal' | 'vertical' | 'diagonal';
export type LineStyle = 'solid' | 'dashed' | 'dotted';
export type MarkerShape = 'circle' | 'square' | 'arrowUp' | 'arrowDown';
export type TradeMarkerType = 'entry' | 'exit';

export interface Point {
  time: Time;
  price: number;
}

export interface LineAnnotation {
  id: string;
  type: LineType;
  startPoint: Point;
  endPoint?: Point;
  color: string;
  lineWidth: number;
  lineStyle: LineStyle;
  label?: string;
}

export interface MarkerAnnotation {
  id: string;
  time: Time;
  price: number;
  shape: MarkerShape;
  color: string;
  size: number;
  text?: string;
  label?: string;
  tradeType?: TradeMarkerType;
}

export interface RectangleAnnotation {
  id: string;
  startPoint: Point;
  endPoint: Point;
  color: string;
  fillColor: string;
  lineWidth: number;
  label?: string;
}

export interface TextAnnotation {
  id: string;
  time: Time;
  price: number;
  text: string;
  fontSize: number;
  color: string;
  backgroundColor?: string;
  label?: string;
}

export interface Annotations {
  lines: LineAnnotation[];
  markers: MarkerAnnotation[];
  rectangles: RectangleAnnotation[];
  texts: TextAnnotation[];
}

export type AnnotationTool = 'select' | 'horizontal' | 'vertical' | 'diagonal' | 'marker' | 'rectangle' | 'text' | 'entry' | 'exit';

export const DEFAULT_LINE_STYLE: Omit<LineAnnotation, 'id' | 'type' | 'startPoint'> = {
  color: '#FFEB3B',
  lineWidth: 2,
  lineStyle: 'solid',
};

export const DEFAULT_MARKER_STYLE: Omit<MarkerAnnotation, 'id' | 'time' | 'price'> = {
  shape: 'arrowUp',
  color: '#4CAF50',
  size: 2,
};

export const DEFAULT_RECTANGLE_STYLE: Omit<RectangleAnnotation, 'id' | 'startPoint' | 'endPoint'> = {
  color: '#2196F3',
  fillColor: 'rgba(33, 150, 243, 0.2)',
  lineWidth: 1,
};

export const DEFAULT_TEXT_STYLE: Omit<TextAnnotation, 'id' | 'time' | 'price' | 'text'> = {
  fontSize: 12,
  color: '#FFFFFF',
  backgroundColor: '#333333',
};

export const ENTRY_MARKER_STYLE: Omit<MarkerAnnotation, 'id' | 'time' | 'price'> = {
  shape: 'arrowUp',
  color: '#4CAF50',
  size: 2,
  text: 'E',
  tradeType: 'entry',
};

export const EXIT_MARKER_STYLE: Omit<MarkerAnnotation, 'id' | 'time' | 'price'> = {
  shape: 'arrowDown',
  color: '#EF5350',
  size: 2,
  text: 'S',
  tradeType: 'exit',
};
