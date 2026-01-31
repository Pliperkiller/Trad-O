/**
 * Tipos y constantes para configuración de zona horaria
 */

export interface TimezoneOption {
  value: string;   // IANA identifier (ej: "America/Bogota")
  label: string;   // Display name
}

export const TIMEZONE_OPTIONS: TimezoneOption[] = [
  { value: 'America/Bogota', label: 'Bogota (UTC-5)' },
  { value: 'America/New_York', label: 'New York (EST)' },
  { value: 'America/Chicago', label: 'Chicago (CST)' },
  { value: 'America/Los_Angeles', label: 'Los Angeles (PST)' },
  { value: 'UTC', label: 'UTC' },
  { value: 'Europe/London', label: 'Londres (GMT)' },
  { value: 'Europe/Madrid', label: 'Madrid (CET)' },
  { value: 'Asia/Tokyo', label: 'Tokyo (JST)' },
];

export const DEFAULT_TIMEZONE = 'America/Bogota';
