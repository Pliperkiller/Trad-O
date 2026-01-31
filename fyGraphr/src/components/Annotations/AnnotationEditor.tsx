import { useState, useEffect } from 'react';
import type {
  LineAnnotation,
  MarkerAnnotation,
  TextAnnotation,
  LineStyle,
  MarkerShape,
} from '../../types';
import styles from './AnnotationEditor.module.css';

type AnyAnnotation = LineAnnotation | MarkerAnnotation | TextAnnotation;

interface AnnotationEditorProps {
  annotation: AnyAnnotation | null;
  onUpdate: (id: string, updates: Partial<AnyAnnotation>) => void;
  onClose: () => void;
}

const LINE_STYLES: { value: LineStyle; label: string }[] = [
  { value: 'solid', label: 'Sólida' },
  { value: 'dashed', label: 'Discontinua' },
  { value: 'dotted', label: 'Punteada' },
];

const MARKER_SHAPES: { value: MarkerShape; label: string }[] = [
  { value: 'arrowUp', label: 'Flecha Arriba' },
  { value: 'arrowDown', label: 'Flecha Abajo' },
  { value: 'circle', label: 'Círculo' },
  { value: 'square', label: 'Cuadrado' },
];

const PRESET_COLORS = [
  '#FFEB3B', // Yellow
  '#4CAF50', // Green
  '#F44336', // Red
  '#2196F3', // Blue
  '#9C27B0', // Purple
  '#FF9800', // Orange
  '#00BCD4', // Cyan
  '#E91E63', // Pink
  '#FFFFFF', // White
  '#757575', // Gray
];

function isLineAnnotation(ann: AnyAnnotation): ann is LineAnnotation {
  return 'lineWidth' in ann && 'lineStyle' in ann && 'type' in ann;
}

function isMarkerAnnotation(ann: AnyAnnotation): ann is MarkerAnnotation {
  return 'shape' in ann && 'size' in ann;
}

function isTextAnnotation(ann: AnyAnnotation): ann is TextAnnotation {
  return 'text' in ann && 'fontSize' in ann;
}

export function AnnotationEditor({ annotation, onUpdate, onClose }: AnnotationEditorProps) {
  const [localState, setLocalState] = useState<Partial<AnyAnnotation>>({});

  useEffect(() => {
    if (annotation) {
      setLocalState({ ...annotation });
    }
  }, [annotation]);

  if (!annotation) return null;

  const handleChange = (key: string, value: unknown) => {
    setLocalState((prev) => ({ ...prev, [key]: value }));
    onUpdate(annotation.id, { [key]: value } as Partial<AnyAnnotation>);
  };

  const getAnnotationType = (): string => {
    if (isLineAnnotation(annotation)) {
      switch (annotation.type) {
        case 'horizontal': return 'Línea Horizontal';
        case 'vertical': return 'Línea Vertical';
        case 'diagonal': return 'Línea de Tendencia';
      }
    }
    if (isMarkerAnnotation(annotation)) return 'Marcador';
    if (isTextAnnotation(annotation)) return 'Texto';
    return 'Anotación';
  };

  return (
    <div className={styles.editor}>
      <div className={styles.header}>
        <span className={styles.title}>{getAnnotationType()}</span>
        <button className={styles.closeButton} onClick={onClose}>×</button>
      </div>

      <div className={styles.content}>
        {/* Color picker - common for all */}
        <div className={styles.field}>
          <label>Color</label>
          <div className={styles.colorPicker}>
            <div className={styles.presetColors}>
              {PRESET_COLORS.map((color) => (
                <button
                  key={color}
                  className={`${styles.colorSwatch} ${(localState as { color?: string }).color === color ? styles.selected : ''}`}
                  style={{ backgroundColor: color }}
                  onClick={() => handleChange('color', color)}
                />
              ))}
            </div>
            <input
              type="color"
              value={(localState as { color?: string }).color || '#FFEB3B'}
              onChange={(e) => handleChange('color', e.target.value)}
              className={styles.customColor}
            />
          </div>
        </div>

        {/* Line-specific options */}
        {isLineAnnotation(annotation) && (
          <>
            <div className={styles.field}>
              <label>Grosor</label>
              <div className={styles.rangeField}>
                <input
                  type="range"
                  min="1"
                  max="4"
                  value={(localState as LineAnnotation).lineWidth || 2}
                  onChange={(e) => handleChange('lineWidth', parseInt(e.target.value))}
                />
                <span>{(localState as LineAnnotation).lineWidth || 2}px</span>
              </div>
            </div>

            <div className={styles.field}>
              <label>Estilo</label>
              <div className={styles.buttonGroup}>
                {LINE_STYLES.map((style) => (
                  <button
                    key={style.value}
                    className={`${styles.styleButton} ${(localState as LineAnnotation).lineStyle === style.value ? styles.selected : ''}`}
                    onClick={() => handleChange('lineStyle', style.value)}
                  >
                    {style.label}
                  </button>
                ))}
              </div>
            </div>

            <div className={styles.field}>
              <label>Etiqueta</label>
              <input
                type="text"
                value={(localState as LineAnnotation).label || ''}
                onChange={(e) => handleChange('label', e.target.value)}
                placeholder="Texto opcional"
                className={styles.textInput}
              />
            </div>
          </>
        )}

        {/* Marker-specific options */}
        {isMarkerAnnotation(annotation) && (
          <>
            <div className={styles.field}>
              <label>Forma</label>
              <div className={styles.buttonGroup}>
                {MARKER_SHAPES.map((shape) => (
                  <button
                    key={shape.value}
                    className={`${styles.styleButton} ${(localState as MarkerAnnotation).shape === shape.value ? styles.selected : ''}`}
                    onClick={() => handleChange('shape', shape.value)}
                  >
                    {shape.label}
                  </button>
                ))}
              </div>
            </div>

            <div className={styles.field}>
              <label>Tamaño</label>
              <div className={styles.rangeField}>
                <input
                  type="range"
                  min="1"
                  max="4"
                  value={(localState as MarkerAnnotation).size || 2}
                  onChange={(e) => handleChange('size', parseInt(e.target.value))}
                />
                <span>{(localState as MarkerAnnotation).size || 2}</span>
              </div>
            </div>

            <div className={styles.field}>
              <label>Texto</label>
              <input
                type="text"
                value={(localState as MarkerAnnotation).text || ''}
                onChange={(e) => handleChange('text', e.target.value)}
                placeholder="Texto opcional"
                className={styles.textInput}
              />
            </div>
          </>
        )}

        {/* Text-specific options */}
        {isTextAnnotation(annotation) && (
          <>
            <div className={styles.field}>
              <label>Texto</label>
              <input
                type="text"
                value={(localState as TextAnnotation).text || ''}
                onChange={(e) => handleChange('text', e.target.value)}
                className={styles.textInput}
              />
            </div>

            <div className={styles.field}>
              <label>Tamaño de fuente</label>
              <div className={styles.rangeField}>
                <input
                  type="range"
                  min="10"
                  max="24"
                  value={(localState as TextAnnotation).fontSize || 12}
                  onChange={(e) => handleChange('fontSize', parseInt(e.target.value))}
                />
                <span>{(localState as TextAnnotation).fontSize || 12}px</span>
              </div>
            </div>

            <div className={styles.field}>
              <label>Color de fondo</label>
              <input
                type="color"
                value={(localState as TextAnnotation).backgroundColor || '#333333'}
                onChange={(e) => handleChange('backgroundColor', e.target.value)}
                className={styles.customColor}
              />
            </div>
          </>
        )}
      </div>
    </div>
  );
}
