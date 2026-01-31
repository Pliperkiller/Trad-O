import { useState, useEffect, useRef, useCallback } from 'react';
import type { Time } from 'lightweight-charts';
import type { CandleData } from '../../types/ohlcv';
import { getApiBaseUrl } from './apiClient';

/**
 * Mensaje de vela recibido del WebSocket
 */
interface CandleMessage {
  type: 'candle' | 'connected' | 'error' | 'pong';
  symbol?: string;
  timeframe?: string;
  exchange?: string;
  data?: {
    time: number;
    open: number;
    high: number;
    low: number;
    close: number;
    volume: number;
  };
  is_closed?: boolean;
  message?: string;
  channel?: string;
}

/**
 * Estado de la conexion WebSocket
 */
type ConnectionState = 'disconnected' | 'connecting' | 'connected' | 'error';

/**
 * Opciones para el hook useLiveCandles
 */
interface UseLiveCandlesOptions {
  exchange: string;
  symbol: string;
  timeframe: string;
  enabled?: boolean;
  onCandle?: (candle: CandleData, isClosed: boolean) => void;
  onError?: (error: string) => void;
  onConnect?: () => void;
  onDisconnect?: () => void;
  reconnectAttempts?: number;
  reconnectDelay?: number;
}

/**
 * Resultado del hook
 */
interface UseLiveCandlesResult {
  // Estado
  connectionState: ConnectionState;
  currentCandle: CandleData | null;
  lastUpdate: Date | null;
  error: string | null;

  // Acciones
  connect: () => void;
  disconnect: () => void;
  sendPing: () => void;
}

/**
 * Hook para recibir velas en tiempo real via WebSocket
 *
 * @example
 * ```tsx
 * const {
 *   connectionState,
 *   currentCandle,
 *   connect,
 *   disconnect
 * } = useLiveCandles({
 *   exchange: 'binance',
 *   symbol: 'BTC/USDT',
 *   timeframe: '1m',
 *   enabled: isLiveMode,
 *   onCandle: (candle, isClosed) => {
 *     if (isClosed) {
 *       // Agregar vela cerrada al historico
 *       setCandles(prev => [...prev, candle]);
 *     } else {
 *       // Actualizar ultima vela
 *       setCandles(prev => [...prev.slice(0, -1), candle]);
 *     }
 *   }
 * });
 * ```
 */
export function useLiveCandles(options: UseLiveCandlesOptions): UseLiveCandlesResult {
  const {
    exchange,
    symbol,
    timeframe,
    enabled = true,
    onCandle,
    onError,
    onConnect,
    onDisconnect,
    reconnectAttempts = 5,
    reconnectDelay = 3000,
  } = options;

  const [connectionState, setConnectionState] = useState<ConnectionState>('disconnected');
  const [currentCandle, setCurrentCandle] = useState<CandleData | null>(null);
  const [lastUpdate, setLastUpdate] = useState<Date | null>(null);
  const [error, setError] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectCountRef = useRef(0);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const pingIntervalRef = useRef<NodeJS.Timeout | null>(null);

  /**
   * Construye la URL del WebSocket
   */
  const getWebSocketUrl = useCallback(() => {
    const apiUrl = getApiBaseUrl();
    // Convertir http(s) a ws(s)
    const wsProtocol = apiUrl.startsWith('https') ? 'wss' : 'ws';
    const host = apiUrl.replace(/^https?:\/\//, '');
    // Encodear el symbol para la URL
    const encodedSymbol = encodeURIComponent(symbol);
    return `${wsProtocol}://${host}/ws/candles/${exchange}/${encodedSymbol}/${timeframe}`;
  }, [exchange, symbol, timeframe]);

  /**
   * Maneja mensajes del WebSocket
   */
  const handleMessage = useCallback(
    (event: MessageEvent) => {
      try {
        const message: CandleMessage = JSON.parse(event.data);

        switch (message.type) {
          case 'connected':
            setConnectionState('connected');
            setError(null);
            reconnectCountRef.current = 0;
            onConnect?.();
            break;

          case 'candle':
            if (message.data) {
              const candle: CandleData = {
                time: message.data.time as Time,
                open: message.data.open,
                high: message.data.high,
                low: message.data.low,
                close: message.data.close,
              };
              setCurrentCandle(candle);
              setLastUpdate(new Date());
              onCandle?.(candle, message.is_closed || false);
            }
            break;

          case 'error':
            const errorMsg = message.message || 'Unknown error';
            setError(errorMsg);
            onError?.(errorMsg);
            break;

          case 'pong':
            // Respuesta al ping, conexion activa
            break;
        }
      } catch (e) {
        console.error('Error parsing WebSocket message:', e);
      }
    },
    [onCandle, onConnect, onError]
  );

  /**
   * Intenta reconectar
   */
  const attemptReconnect = useCallback(() => {
    if (reconnectCountRef.current >= reconnectAttempts) {
      setError(`Failed to reconnect after ${reconnectAttempts} attempts`);
      setConnectionState('error');
      return;
    }

    reconnectCountRef.current += 1;
    console.log(`Reconnecting... attempt ${reconnectCountRef.current}/${reconnectAttempts}`);

    reconnectTimeoutRef.current = setTimeout(() => {
      connect();
    }, reconnectDelay);
  }, [reconnectAttempts, reconnectDelay]);

  /**
   * Conecta al WebSocket
   */
  const connect = useCallback(() => {
    // Limpiar conexion anterior
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }

    if (!enabled || !exchange || !symbol || !timeframe) {
      return;
    }

    setConnectionState('connecting');
    setError(null);

    const url = getWebSocketUrl();
    console.log('Connecting to WebSocket:', url);

    try {
      const ws = new WebSocket(url);

      ws.onopen = () => {
        console.log('WebSocket connected');
        // Iniciar ping interval para mantener conexion viva
        pingIntervalRef.current = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: 'ping' }));
          }
        }, 30000); // Ping cada 30 segundos
      };

      ws.onmessage = handleMessage;

      ws.onerror = (event) => {
        console.error('WebSocket error:', event);
        setError('WebSocket connection error');
        setConnectionState('error');
      };

      ws.onclose = (event) => {
        console.log('WebSocket closed:', event.code, event.reason);
        setConnectionState('disconnected');
        onDisconnect?.();

        // Limpiar ping interval
        if (pingIntervalRef.current) {
          clearInterval(pingIntervalRef.current);
          pingIntervalRef.current = null;
        }

        // Intentar reconectar si no fue cierre intencional
        if (enabled && event.code !== 1000) {
          attemptReconnect();
        }
      };

      wsRef.current = ws;
    } catch (e) {
      console.error('Failed to create WebSocket:', e);
      setError('Failed to create WebSocket connection');
      setConnectionState('error');
    }
  }, [enabled, exchange, symbol, timeframe, getWebSocketUrl, handleMessage, onDisconnect, attemptReconnect]);

  /**
   * Desconecta del WebSocket
   */
  const disconnect = useCallback(() => {
    // Cancelar reconexion pendiente
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }

    // Limpiar ping interval
    if (pingIntervalRef.current) {
      clearInterval(pingIntervalRef.current);
      pingIntervalRef.current = null;
    }

    // Cerrar WebSocket
    if (wsRef.current) {
      wsRef.current.close(1000, 'User disconnect');
      wsRef.current = null;
    }

    reconnectCountRef.current = 0;
    setConnectionState('disconnected');
    setCurrentCandle(null);
    setError(null);
  }, []);

  /**
   * Envia ping al servidor
   */
  const sendPing = useCallback(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'ping' }));
    }
  }, []);

  // Conectar/desconectar cuando cambian las opciones
  useEffect(() => {
    if (enabled) {
      connect();
    } else {
      disconnect();
    }

    return () => {
      disconnect();
    };
  }, [enabled, exchange, symbol, timeframe]);

  return {
    connectionState,
    currentCandle,
    lastUpdate,
    error,
    connect,
    disconnect,
    sendPing,
  };
}

export default useLiveCandles;
