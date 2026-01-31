/**
 * Selector de zona horaria
 * Dropdown compacto para el header del Dashboard
 */

import { useTimezoneStore } from '../../stores/timezoneStore';
import { TIMEZONE_OPTIONS } from '../../types/timezone';
import styles from './TimezoneSelector.module.css';

export function TimezoneSelector() {
  const { timezone, setTimezone } = useTimezoneStore();

  return (
    <div className={styles.container}>
      <label className={styles.label}>TZ:</label>
      <select
        className={styles.select}
        value={timezone}
        onChange={(e) => setTimezone(e.target.value)}
        title="Zona horaria para mostrar timestamps"
      >
        {TIMEZONE_OPTIONS.map((tz) => (
          <option key={tz.value} value={tz.value}>
            {tz.label}
          </option>
        ))}
      </select>
    </div>
  );
}

export default TimezoneSelector;
