/**
 * Utilidades para formateo de timestamps con zona horaria
 */

/**
 * Formatea un timestamp con opciones personalizables
 * @param timestamp - Unix timestamp (segundos o milisegundos) o ISO string
 * @param timezone - IANA timezone identifier (ej: "America/Bogota")
 * @param options - Opciones de Intl.DateTimeFormat
 */
export function formatTimestamp(
  timestamp: number | string,
  timezone: string,
  options?: Intl.DateTimeFormatOptions
): string {
  const date = toDate(timestamp);

  const defaultOptions: Intl.DateTimeFormatOptions = {
    timeZone: timezone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
    ...options,
  };

  return date.toLocaleString('es-CO', defaultOptions);
}

/**
 * Formatea solo la hora (HH:MM:SS)
 */
export function formatTime(timestamp: number | string, timezone: string): string {
  const date = toDate(timestamp);

  return date.toLocaleString('es-CO', {
    timeZone: timezone,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  });
}

/**
 * Formatea solo la fecha (YYYY-MM-DD)
 */
export function formatDate(timestamp: number | string, timezone: string): string {
  const date = toDate(timestamp);

  return date.toLocaleString('es-CO', {
    timeZone: timezone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  });
}

/**
 * Formatea fecha y hora corta (DD/MM HH:MM)
 */
export function formatDateTimeShort(timestamp: number | string, timezone: string): string {
  const date = toDate(timestamp);

  return date.toLocaleString('es-CO', {
    timeZone: timezone,
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

/**
 * Convierte timestamp a Date object
 * Maneja Unix timestamps en segundos y milisegundos, asi como ISO strings
 */
function toDate(timestamp: number | string): Date {
  if (typeof timestamp === 'string') {
    return new Date(timestamp);
  }

  // Si el timestamp es menor a 10^12, asumimos que esta en segundos
  // (Unix timestamp en segundos va hasta ~2033 con valores < 2x10^9)
  if (timestamp < 1e12) {
    return new Date(timestamp * 1000);
  }

  return new Date(timestamp);
}

/**
 * Obtiene el offset UTC de una zona horaria en formato legible
 * @param timezone - IANA timezone identifier
 * @returns Offset en formato "+HH:MM" o "-HH:MM"
 */
export function getTimezoneOffset(timezone: string): string {
  const now = new Date();
  const formatter = new Intl.DateTimeFormat('en-US', {
    timeZone: timezone,
    timeZoneName: 'shortOffset',
  });

  const parts = formatter.formatToParts(now);
  const offsetPart = parts.find(p => p.type === 'timeZoneName');

  return offsetPart?.value || '';
}

/**
 * Formatea un timestamp para el eje de tiempo del grafico
 * Retorna formato corto dependiendo del timeframe
 */
export function formatChartTime(timestamp: number, timezone: string): string {
  const date = toDate(timestamp);

  return date.toLocaleString('es-CO', {
    timeZone: timezone,
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}
