/**
 * Store de Zustand para configuración de zona horaria
 * Persiste en localStorage
 */

import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { DEFAULT_TIMEZONE } from '../types/timezone';

interface TimezoneState {
  timezone: string;
  setTimezone: (tz: string) => void;
}

export const useTimezoneStore = create<TimezoneState>()(
  persist(
    (set) => ({
      timezone: DEFAULT_TIMEZONE,
      setTimezone: (tz: string) => set({ timezone: tz }),
    }),
    {
      name: 'fygraphr-timezone',
    }
  )
);
