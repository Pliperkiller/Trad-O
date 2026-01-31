/**
 * Hook para controlar sesiones de Paper Trading
 *
 * Permite iniciar, detener, pausar y monitorear sesiones de paper trading
 * con actualizaciones en tiempo real via WebSocket.
 */

import { useState, useCallback, useRef, useEffect } from 'react';
import {
  getPaperTradingStrategies,
  startPaperTrading,
  listPaperTradingSessions,
  getPaperTradingSession,
  stopPaperTrading,
  pausePaperTrading,
  resumePaperTrading,
  deletePaperTrading,
  getPaperTradingWebSocketUrl,
  type PaperTradingStrategyInfo,
  type PaperTradingSessionRequest,
  type PaperTradingSession,
  type PaperTradingSessionState,
  type PaperTradingState,
  type PaperTradingPosition,
  type PaperTradingTrade,
} from './apiClient';

// Re-export types
export type {
  PaperTradingStrategyInfo,
  PaperTradingSessionRequest,
  PaperTradingSession,
  PaperTradingSessionState,
  PaperTradingState,
  PaperTradingPosition,
  PaperTradingTrade,
};

export type WebSocketStatus = 'disconnected' | 'connecting' | 'connected' | 'error';

export interface UsePaperTradingOptions {
  /** Auto-cargar estrategias al montar */
  autoLoadStrategies?: boolean;
  /** Intervalo de polling para estado (ms) - usado si WebSocket falla */
  pollingInterval?: number;
}

export interface UsePaperTradingReturn {
  /** Estrategias disponibles */
  strategies: PaperTradingStrategyInfo[];
  /** Sesiones existentes */
  sessions: PaperTradingSession[];
  /** Sesion activa actual */
  activeSession: PaperTradingSessionState | null;
  /** ID de la sesion activa */
  activeSessionId: string | null;
  /** Estado del WebSocket */
  wsStatus: WebSocketStatus;
  /** Si esta cargando */
  isLoading: boolean;
  /** Error actual */
  error: string | null;
  /** Carga las estrategias */
  loadStrategies: () => Promise<void>;
  /** Recarga la lista de sesiones */
  refreshSessions: () => Promise<void>;
  /** Inicia una nueva sesion */
  start: (request: PaperTradingSessionRequest) => Promise<string>;
  /** Detiene la sesion activa */
  stop: () => Promise<void>;
  /** Pausa la sesion activa */
  pause: () => Promise<void>;
  /** Reanuda la sesion activa */
  resume: () => Promise<void>;
  /** Conecta a una sesion existente */
  connectToSession: (sessionId: string) => Promise<void>;
  /** Desconecta de la sesion activa */
  disconnect: () => void;
  /** Elimina una sesion */
  deleteSession: (sessionId: string) => Promise<void>;
}

export function usePaperTrading(options: UsePaperTradingOptions = {}): UsePaperTradingReturn {
  const { autoLoadStrategies = true, pollingInterval = 2000 } = options;

  const [strategies, setStrategies] = useState<PaperTradingStrategyInfo[]>([]);
  const [sessions, setSessions] = useState<PaperTradingSession[]>([]);
  const [activeSession, setActiveSession] = useState<PaperTradingSessionState | null>(null);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [wsStatus, setWsStatus] = useState<WebSocketStatus>('disconnected');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const pollingRef = useRef<NodeJS.Timeout | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);

  /**
   * Carga las estrategias disponibles
   */
  const loadStrategies = useCallback(async () => {
    try {
      const data = await getPaperTradingStrategies();
      setStrategies(data);
    } catch (err) {
      console.error('Error loading paper trading strategies:', err);
    }
  }, []);

  /**
   * Recarga la lista de sesiones
   */
  const refreshSessions = useCallback(async () => {
    try {
      const data = await listPaperTradingSessions();
      setSessions(data);
    } catch (err) {
      console.error('Error loading paper trading sessions:', err);
    }
  }, []);

  /**
   * Cierra el WebSocket
   */
  const closeWebSocket = useCallback(() => {
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    if (pollingRef.current) {
      clearInterval(pollingRef.current);
      pollingRef.current = null;
    }
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
    setWsStatus('disconnected');
  }, []);

  /**
   * Conecta al WebSocket de una sesion
   */
  const connectWebSocket = useCallback(
    (sessionId: string) => {
      closeWebSocket();

      const wsUrl = getPaperTradingWebSocketUrl(sessionId);
      setWsStatus('connecting');

      try {
        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        ws.onopen = () => {
          setWsStatus('connected');
          setError(null);
        };

        ws.onmessage = (event) => {
          try {
            const message = JSON.parse(event.data);

            switch (message.type) {
              case 'connected':
                // Estado inicial recibido
                if (message.data?.state) {
                  setActiveSession((prev) =>
                    prev ? { ...prev, state: message.data.state } : null
                  );
                }
                break;

              case 'state':
                // Actualización de estado
                setActiveSession((prev) =>
                  prev ? { ...prev, state: message.data } : null
                );
                break;

              case 'trade':
                // Nuevo trade ejecutado
                setActiveSession((prev) => {
                  if (!prev) return null;
                  return {
                    ...prev,
                    recent_trades: [message.data, ...prev.recent_trades.slice(0, 19)],
                  };
                });
                break;

              case 'candle':
                // Nueva vela (opcional, para logging)
                break;

              case 'paused':
              case 'resumed':
                // Confirmar pause/resume
                break;
            }
          } catch (err) {
            console.error('Error parsing WebSocket message:', err);
          }
        };

        ws.onerror = () => {
          setWsStatus('error');
          setError('WebSocket connection error');
        };

        ws.onclose = () => {
          setWsStatus('disconnected');
          wsRef.current = null;

          // Intentar reconectar despues de 5 segundos si hay sesion activa
          if (activeSessionId) {
            reconnectTimeoutRef.current = setTimeout(() => {
              if (activeSessionId) {
                connectWebSocket(activeSessionId);
              }
            }, 5000);
          }
        };
      } catch (err) {
        setWsStatus('error');
        setError('Failed to connect WebSocket');

        // Fallback a polling
        startPolling(sessionId);
      }
    },
    [activeSessionId, closeWebSocket]
  );

  /**
   * Inicia polling como fallback
   */
  const startPolling = useCallback(
    (sessionId: string) => {
      if (pollingRef.current) {
        clearInterval(pollingRef.current);
      }

      const poll = async () => {
        try {
          const data = await getPaperTradingSession(sessionId);
          setActiveSession(data);
        } catch (err) {
          console.error('Error polling session:', err);
        }
      };

      poll();
      pollingRef.current = setInterval(poll, pollingInterval);
    },
    [pollingInterval]
  );

  /**
   * Conecta a una sesion existente
   */
  const connectToSession = useCallback(
    async (sessionId: string) => {
      try {
        setIsLoading(true);
        setError(null);

        // Obtener estado inicial
        const data = await getPaperTradingSession(sessionId);
        setActiveSession(data);
        setActiveSessionId(sessionId);

        // Conectar WebSocket
        connectWebSocket(sessionId);
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Error connecting to session';
        setError(message);
        throw err;
      } finally {
        setIsLoading(false);
      }
    },
    [connectWebSocket]
  );

  /**
   * Inicia una nueva sesion
   */
  const start = useCallback(
    async (request: PaperTradingSessionRequest): Promise<string> => {
      try {
        setIsLoading(true);
        setError(null);

        const response = await startPaperTrading(request);
        const sessionId = response.session_id;

        // Conectar a la nueva sesion
        await connectToSession(sessionId);

        // Actualizar lista de sesiones
        refreshSessions();

        return sessionId;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Error starting paper trading';
        setError(message);
        throw err;
      } finally {
        setIsLoading(false);
      }
    },
    [connectToSession, refreshSessions]
  );

  /**
   * Detiene la sesion activa
   */
  const stop = useCallback(async () => {
    if (!activeSessionId) return;

    try {
      setIsLoading(true);
      await stopPaperTrading(activeSessionId);
      closeWebSocket();
      setActiveSession(null);
      setActiveSessionId(null);
      refreshSessions();
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Error stopping session';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [activeSessionId, closeWebSocket, refreshSessions]);

  /**
   * Pausa la sesion activa
   */
  const pause = useCallback(async () => {
    if (!activeSessionId) return;

    try {
      await pausePaperTrading(activeSessionId);

      // Enviar comando por WebSocket tambien
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ command: 'pause' }));
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Error pausing session';
      setError(message);
    }
  }, [activeSessionId]);

  /**
   * Reanuda la sesion activa
   */
  const resume = useCallback(async () => {
    if (!activeSessionId) return;

    try {
      await resumePaperTrading(activeSessionId);

      // Enviar comando por WebSocket tambien
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ command: 'resume' }));
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Error resuming session';
      setError(message);
    }
  }, [activeSessionId]);

  /**
   * Desconecta de la sesion activa
   */
  const disconnect = useCallback(() => {
    closeWebSocket();
    setActiveSession(null);
    setActiveSessionId(null);
  }, [closeWebSocket]);

  /**
   * Elimina una sesion
   */
  const deleteSession = useCallback(
    async (sessionId: string) => {
      try {
        await deletePaperTrading(sessionId);

        // Si es la sesion activa, desconectar
        if (sessionId === activeSessionId) {
          disconnect();
        }

        refreshSessions();
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Error deleting session';
        setError(message);
      }
    },
    [activeSessionId, disconnect, refreshSessions]
  );

  // Auto-cargar estrategias
  useEffect(() => {
    if (autoLoadStrategies) {
      loadStrategies();
    }
  }, [autoLoadStrategies, loadStrategies]);

  // Cleanup al desmontar
  useEffect(() => {
    return () => {
      closeWebSocket();
    };
  }, [closeWebSocket]);

  return {
    strategies,
    sessions,
    activeSession,
    activeSessionId,
    wsStatus,
    isLoading,
    error,
    loadStrategies,
    refreshSessions,
    start,
    stop,
    pause,
    resume,
    connectToSession,
    disconnect,
    deleteSession,
  };
}
