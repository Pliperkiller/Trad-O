/**
 * Cliente API centralizado para Trad-loop
 *
 * Proporciona funciones para todos los endpoints de la API de Trad-loop,
 * incluyendo los nuevos endpoints de DataExtractor para exchanges y OHLCV.
 */

// ============ Configuracion ============

// Detectar automáticamente la URL del backend basándose en el hostname actual
// Si estamos en localhost, usar localhost. Si no, usar la misma IP/hostname del servidor.
function getDefaultApiUrl(): string {
  if (typeof window === 'undefined') {
    return 'http://localhost:8000';
  }
  const hostname = window.location.hostname;
  // Si es localhost o 127.0.0.1, usar localhost
  if (hostname === 'localhost' || hostname === '127.0.0.1') {
    return 'http://localhost:8000';
  }
  // Si no, usar la misma IP/hostname donde está el frontend
  return `http://${hostname}:8000`;
}

const DEFAULT_API_URL = getDefaultApiUrl();

let apiBaseUrl = DEFAULT_API_URL;

/**
 * Configura la URL base de la API
 */
export function setApiBaseUrl(url: string): void {
  apiBaseUrl = url;
}

/**
 * Obtiene la URL base actual
 */
export function getApiBaseUrl(): string {
  return apiBaseUrl;
}

// ============ Tipos ============

export interface ExchangeCategory {
  tier_1: string[];
  tier_2: string[];
  futures: string[];
  dex: string[];
  all: string[];
}

export interface ExchangesResponse {
  exchanges: string[];
  by_category: ExchangeCategory;
  configured: string[];
}

export interface ExchangeInfo {
  exchange_id: string;
  name: string;
  has_ohlcv: boolean;
  supported_timeframes: string[];
  rate_limit: number;
}

export interface SymbolsResponse {
  exchange: string;
  count: number;
  symbols: string[];
}

export interface SymbolsCatalogResponse {
  exchange: string;
  total: number;
  popular: string[];
  by_quote: Record<string, string[]>;
  quote_currencies: string[];
}

export interface OHLCVCandle {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface OHLCVResponse {
  symbol: string;
  timeframe: string;
  exchange: string;
  count: number;
  warmup_count: number;  // Número de velas de warmup al inicio (para cálculo de indicadores)
  data: OHLCVCandle[];
}

export interface HealthCheckResponse {
  service: string;
  status: string;
  version: string;
  data_extractor: boolean;
}

// ============ Error Handling ============

export class ApiError extends Error {
  status: number;
  detail?: string;

  constructor(message: string, status: number, detail?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail: string | undefined;
    try {
      const errorData = await response.json();
      detail = errorData.detail;
    } catch (_e) {
      // Si no se puede parsear el error, usar el status text
    }
    throw new ApiError(
      `API Error: ${response.status} ${response.statusText}`,
      response.status,
      detail
    );
  }
  return response.json();
}

// ============ Endpoints de Health ============

/**
 * Verifica el estado de la API
 */
export async function healthCheck(): Promise<HealthCheckResponse> {
  const response = await fetch(`${apiBaseUrl}/`);
  return handleResponse<HealthCheckResponse>(response);
}

// ============ Endpoints de Exchanges ============

/**
 * Obtiene la lista de todos los exchanges disponibles
 */
export async function getExchanges(): Promise<ExchangesResponse> {
  const response = await fetch(`${apiBaseUrl}/api/v1/exchanges`);
  return handleResponse<ExchangesResponse>(response);
}

/**
 * Obtiene informacion detallada de un exchange
 */
export async function getExchangeInfo(exchangeId: string): Promise<ExchangeInfo> {
  const response = await fetch(`${apiBaseUrl}/api/v1/exchanges/${exchangeId}/info`);
  return handleResponse<ExchangeInfo>(response);
}

/**
 * Obtiene los simbolos disponibles en un exchange
 */
export async function getSymbols(exchangeId: string): Promise<SymbolsResponse> {
  const response = await fetch(`${apiBaseUrl}/api/v1/exchanges/${exchangeId}/symbols`);
  return handleResponse<SymbolsResponse>(response);
}

/**
 * Obtiene un catalogo organizado de simbolos
 * Incluye simbolos populares y agrupados por moneda cotizada
 */
export async function getSymbolsCatalog(exchangeId: string): Promise<SymbolsCatalogResponse> {
  const response = await fetch(`${apiBaseUrl}/api/v1/exchanges/${exchangeId}/symbols/catalog`);
  return handleResponse<SymbolsCatalogResponse>(response);
}

// ============ Endpoints de OHLCV ============

export interface GetOHLCVParams {
  exchange: string;
  symbol: string;
  timeframe: string;
  start: string; // ISO format
  end: string; // ISO format
  /** Clear cache of other symbols before fetching (default: false to preserve cache for backtest/optimization) */
  clearCache?: boolean;
}

/**
 * Obtiene datos OHLCV de un exchange
 */
export async function getOHLCV(params: GetOHLCVParams): Promise<OHLCVResponse> {
  const queryParams = new URLSearchParams({
    exchange: params.exchange,
    symbol: params.symbol,
    timeframe: params.timeframe,
    start: params.start,
    end: params.end,
    // Default to false to preserve cache for backtest/optimization
    clear_cache: (params.clearCache ?? false).toString(),
  });

  const response = await fetch(`${apiBaseUrl}/api/v1/ohlcv?${queryParams}`);
  return handleResponse<OHLCVResponse>(response);
}

// ============ Re-exportar tipos de trades existentes ============

// Los tipos de trades ya estan definidos en types.ts
// Aqui solo agregamos funciones de API que no estaban en useTrades

export interface StrategyInfo {
  id: string;
  name: string;
  symbol: string;
  timeframe: string;
  totalTrades: number;
  isActive: boolean;
}

export interface StrategiesResponse {
  strategies: StrategyInfo[];
}

/**
 * Obtiene la lista de estrategias registradas
 */
export async function getStrategies(): Promise<StrategiesResponse> {
  const response = await fetch(`${apiBaseUrl}/api/v1/strategies`);
  const data = await handleResponse<{
    strategies: Array<{
      id: string;
      name: string;
      symbol: string;
      timeframe: string;
      total_trades: number;
      is_active: boolean;
    }>;
  }>(response);

  // Transformar snake_case a camelCase
  return {
    strategies: data.strategies.map((s) => ({
      id: s.id,
      name: s.name,
      symbol: s.symbol,
      timeframe: s.timeframe,
      totalTrades: s.total_trades,
      isActive: s.is_active,
    })),
  };
}

// ============ Timeframes disponibles ============

export const AVAILABLE_TIMEFRAMES = [
  { value: '1m', label: '1 min' },
  { value: '5m', label: '5 min' },
  { value: '15m', label: '15 min' },
  { value: '30m', label: '30 min' },
  { value: '1h', label: '1 hora' },
  { value: '2h', label: '2 horas' },
  { value: '4h', label: '4 horas' },
  { value: '6h', label: '6 horas' },
  { value: '12h', label: '12 horas' },
  { value: '1d', label: '1 dia' },
  { value: '3d', label: '3 dias' },
  { value: '1w', label: '1 semana' },
  { value: '1M', label: '1 mes' },
] as const;

export type TimeframeValue = (typeof AVAILABLE_TIMEFRAMES)[number]['value'];

// ============ Tipos de Backtest y Optimizacion ============

export interface StrategyParameter {
  name: string;
  type: string; // 'int', 'float', 'bool', 'str'
  default: number | string | boolean;
  min_value?: number;
  max_value?: number;
  step?: number;
  description: string;
}

export interface StrategyDefinition {
  id: string;
  name: string;
  description: string;
  parameters: StrategyParameter[];
}

export interface JobProgress {
  current: number;
  total: number;
  percentage: number;
  message: string;
}

export interface JobResult {
  success: boolean;
  data?: Record<string, unknown>;
  error?: string;
}

export interface JobStatus {
  job_id: string;
  type: 'backtest' | 'optimization';
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
  progress: JobProgress;
  result?: JobResult;
  created_at: string;
  started_at?: string;
  completed_at?: string;
}

export interface BacktestRequest {
  strategy_id: string;
  exchange: string;
  symbol: string;
  timeframe: string;
  start_date: string;
  end_date: string;
  initial_capital?: number;
  maker_fee?: number;  // Fee para órdenes limit (%)
  taker_fee?: number;  // Fee para órdenes market (%)
  slippage?: number;
  parameters?: Record<string, number | string | boolean>;
  /** Datos OHLCV locales (si se proporcionan, no se descargan del exchange) */
  ohlcv_data?: OHLCVCandle[];
}

export interface BacktestJobResponse {
  job_id: string;
  status: string;
  message: string;
}

export interface BacktestTrade {
  id: number;
  entry_time: string;
  exit_time: string;
  entry_price: number;
  exit_price: number;
  quantity: number;
  position_type: 'LONG' | 'SHORT';
  pnl: number;
  return_pct: number;
  reason: string;
  // Detalles de comisiones
  commission_total?: number;
  commission_entry?: number;
  commission_entry_type?: 'maker' | 'taker';
  commission_exit?: number;
  commission_exit_type?: 'maker' | 'taker';
  // Nuevos campos para exportación CSV
  entry_equity?: number;
  exit_equity?: number;
  stop_loss_price?: number;
  take_profit_price?: number;
  bars_open?: number;
  cumulative_pnl?: number;
  // Campos para trades parciales (vinculación de grupo)
  is_partial?: boolean;
  parent_trade_id?: number | null;
  partial_sequence?: number;
  group_id?: string | null;
}

export interface BacktestMetrics {
  total_return_pct: number;
  sharpe_ratio: number;
  max_drawdown_pct: number;
  win_rate_pct: number;
  win_rate_grouped_pct?: number;  // Win rate por posición (agrupando cierres parciales)
  total_positions?: number;        // Total de posiciones (grupos + individuales)
  profit_factor: number;
  total_trades: number;
  avg_trade_return: number;
  [key: string]: number | undefined;
}

export interface BacktestResult {
  metrics: BacktestMetrics;
  trades: BacktestTrade[];
  equity_curve: number[];
  total_trades: number;
  total_positions?: number;  // Total de posiciones (para mostrar en UI)
  data_points: number;
}

export interface OptimizationParameterRange {
  name: string;
  type?: string;
  min: number;
  max: number;
  step?: number;
}

export interface OptimizationRequest {
  strategy_id: string;
  exchange: string;
  symbol: string;
  timeframe: string;
  start_date: string;
  end_date: string;
  initial_capital?: number;
  method?: 'grid' | 'random' | 'bayesian' | 'genetic' | 'walk_forward';
  objective_metric?: string;
  parameters: OptimizationParameterRange[];
  max_iterations?: number;
  train_split?: number; // Porcentaje de datos para entrenamiento (0.0 - 1.0)
  // Parámetros específicos de Walk-Forward
  n_splits?: number; // Número de splits para walk-forward (default: 5)
  anchored?: boolean; // Si true, ventana de train se expande. Si false, rolling window (default: true)
  gap?: number; // Filas de separación entre train y test (default: 0)
  /** Datos OHLCV locales (si se proporcionan, no se descargan del exchange) */
  ohlcv_data?: OHLCVCandle[];
}

export interface OptimizationResultEntry {
  params: Record<string, number>;
  score: number;
}

export interface OptimizationMetrics {
  total_return_pct?: number | null;
  sharpe_ratio?: number | null;
  max_drawdown_pct?: number | null;
  win_rate_pct?: number | null;
  profit_factor?: number | null;
  total_trades?: number | null;
  avg_trade_return?: number | null;
  error?: string;
  [key: string]: number | string | null | undefined;
}

export interface WalkForwardMetrics {
  robustness_score: number;
  consistency_ratio: number;
  avg_is_score: number;
  avg_oos_score: number;
  n_splits: number;
  aggregated_metrics: {
    avg_oos_score?: number;
    std_oos_score?: number;
    avg_degradation_pct?: number;
    total_return_pct?: number;
    sharpe_ratio?: number;
    max_drawdown_pct?: number;
    win_rate_pct?: number;
    total_trades?: number;
    positive_oos_ratio?: number;
    [key: string]: number | undefined;
  };
}

export interface OptimizationResult {
  best_params: Record<string, number>;
  best_score: number;
  method: string;
  iterations: number;
  all_results: OptimizationResultEntry[];
  objective_metric: string;
  train_split?: number;
  train_samples?: number;
  test_samples?: number;
  train_metrics?: OptimizationMetrics | null;
  test_metrics?: OptimizationMetrics | null;
  walk_forward?: WalkForwardMetrics | null;
}

// ============ Endpoints de Estrategias ============

/**
 * Obtiene las estrategias disponibles para backtest/optimizacion
 */
export async function getAvailableStrategies(): Promise<StrategyDefinition[]> {
  const response = await fetch(`${apiBaseUrl}/api/v1/strategies/available`);
  return handleResponse<StrategyDefinition[]>(response);
}

// ============ Endpoints de Backtest ============

/**
 * Inicia un backtest asincrono
 */
export async function startBacktest(request: BacktestRequest): Promise<BacktestJobResponse> {
  const response = await fetch(`${apiBaseUrl}/api/v1/backtest/run`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  });
  return handleResponse<BacktestJobResponse>(response);
}

/**
 * Obtiene el estado de un backtest
 */
export async function getBacktestStatus(jobId: string): Promise<JobStatus> {
  const response = await fetch(`${apiBaseUrl}/api/v1/backtest/${jobId}`);
  return handleResponse<JobStatus>(response);
}

/**
 * Cancela un backtest en ejecucion
 */
export async function cancelBacktest(jobId: string): Promise<{ job_id: string; cancelled: boolean; message: string }> {
  const response = await fetch(`${apiBaseUrl}/api/v1/backtest/${jobId}/cancel`, {
    method: 'POST',
  });
  return handleResponse(response);
}

/**
 * Lista todos los backtests
 */
export async function listBacktests(): Promise<JobStatus[]> {
  const response = await fetch(`${apiBaseUrl}/api/v1/backtest`);
  return handleResponse<JobStatus[]>(response);
}

// ============ Endpoints de Optimizacion ============

/**
 * Inicia una optimizacion asincrona
 */
export async function startOptimization(request: OptimizationRequest): Promise<BacktestJobResponse> {
  const response = await fetch(`${apiBaseUrl}/api/v1/optimize/run`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  });
  return handleResponse<BacktestJobResponse>(response);
}

/**
 * Obtiene el estado de una optimizacion
 */
export async function getOptimizationStatus(jobId: string): Promise<JobStatus> {
  const response = await fetch(`${apiBaseUrl}/api/v1/optimize/${jobId}`);
  return handleResponse<JobStatus>(response);
}

/**
 * Cancela una optimizacion en ejecucion
 */
export async function cancelOptimization(jobId: string): Promise<{ job_id: string; cancelled: boolean }> {
  const response = await fetch(`${apiBaseUrl}/api/v1/optimize/${jobId}/cancel`, {
    method: 'POST',
  });
  return handleResponse(response);
}

/**
 * Lista todas las optimizaciones
 */
export async function listOptimizations(): Promise<JobStatus[]> {
  const response = await fetch(`${apiBaseUrl}/api/v1/optimize`);
  return handleResponse<JobStatus[]>(response);
}

// ============ Endpoints de Jobs General ============

/**
 * Lista todos los jobs (backtests y optimizaciones)
 */
export async function listAllJobs(): Promise<JobStatus[]> {
  const response = await fetch(`${apiBaseUrl}/api/v1/jobs`);
  return handleResponse<JobStatus[]>(response);
}

// ============ Tipos de Paper Trading ============

export interface PaperTradingStrategyInfo {
  id: string;
  name: string;
  description: string;
  parameters: StrategyParameter[];
}

export interface PaperTradingSessionRequest {
  strategy_id: string;
  exchange: string;
  symbol: string;
  timeframe?: string;
  initial_balance?: number;
  risk_per_trade?: number;
  max_position_size?: number;
  commission?: number;
  parameters?: Record<string, number | string | boolean>;
}

export interface PaperTradingPosition {
  id: string;
  symbol: string;
  side: 'long' | 'short';
  entry_price: number;
  quantity: number;
  entry_time: string;
  stop_loss?: number;
  take_profit?: number;
  unrealized_pnl: number;
  commission_paid: number;
}

export interface PaperTradingTrade {
  id: string;
  symbol: string;
  side: 'long' | 'short';
  entry_price: number;
  exit_price: number;
  quantity: number;
  entry_time: string;
  exit_time: string;
  pnl: number;
  return_pct: number;
  commission: number;
  exit_reason: string;
}

export interface PaperTradingState {
  is_running: boolean;
  is_paused: boolean;
  symbol: string;
  strategy_name: string;
  start_time?: string;
  current_price: number;
  balance: number;
  equity: number;
  open_positions: number;
  total_trades: number;
  winning_trades: number;
  win_rate: number;
  realized_pnl: number;
  unrealized_pnl: number;
  last_update: string;
}

export interface PaperTradingSession {
  id: string;
  strategy_id: string;
  symbol: string;
  timeframe: string;
  created_at: string;
  is_running: boolean;
  is_paused: boolean;
  state?: PaperTradingState;
}

export interface PaperTradingSessionState {
  session_id: string;
  state: PaperTradingState;
  positions: PaperTradingPosition[];
  recent_trades: PaperTradingTrade[];
  performance: Record<string, unknown>;
}

// ============ Endpoints de Paper Trading ============

/**
 * Obtiene las estrategias disponibles para paper trading
 */
export async function getPaperTradingStrategies(): Promise<PaperTradingStrategyInfo[]> {
  const response = await fetch(`${apiBaseUrl}/api/v1/paper-trading/strategies`);
  return handleResponse<PaperTradingStrategyInfo[]>(response);
}

/**
 * Inicia una sesion de paper trading
 */
export async function startPaperTrading(request: PaperTradingSessionRequest): Promise<{ session_id: string; status: string; message: string }> {
  const response = await fetch(`${apiBaseUrl}/api/v1/paper-trading/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  });
  return handleResponse(response);
}

/**
 * Lista todas las sesiones de paper trading
 */
export async function listPaperTradingSessions(): Promise<PaperTradingSession[]> {
  const response = await fetch(`${apiBaseUrl}/api/v1/paper-trading/sessions`);
  return handleResponse<PaperTradingSession[]>(response);
}

/**
 * Obtiene el estado de una sesion de paper trading
 */
export async function getPaperTradingSession(sessionId: string): Promise<PaperTradingSessionState> {
  const response = await fetch(`${apiBaseUrl}/api/v1/paper-trading/${sessionId}`);
  return handleResponse<PaperTradingSessionState>(response);
}

/**
 * Detiene una sesion de paper trading
 */
export async function stopPaperTrading(sessionId: string): Promise<{ session_id: string; stopped: boolean; final_state: PaperTradingState }> {
  const response = await fetch(`${apiBaseUrl}/api/v1/paper-trading/${sessionId}/stop`, {
    method: 'POST',
  });
  return handleResponse(response);
}

/**
 * Pausa una sesion de paper trading
 */
export async function pausePaperTrading(sessionId: string): Promise<{ session_id: string; paused: boolean }> {
  const response = await fetch(`${apiBaseUrl}/api/v1/paper-trading/${sessionId}/pause`, {
    method: 'POST',
  });
  return handleResponse(response);
}

/**
 * Reanuda una sesion pausada
 */
export async function resumePaperTrading(sessionId: string): Promise<{ session_id: string; resumed: boolean }> {
  const response = await fetch(`${apiBaseUrl}/api/v1/paper-trading/${sessionId}/resume`, {
    method: 'POST',
  });
  return handleResponse(response);
}

/**
 * Elimina una sesion de paper trading
 */
export async function deletePaperTrading(sessionId: string): Promise<{ session_id: string; deleted: boolean }> {
  const response = await fetch(`${apiBaseUrl}/api/v1/paper-trading/${sessionId}`, {
    method: 'DELETE',
  });
  return handleResponse(response);
}

/**
 * Obtiene los trades de una sesion
 */
export async function getPaperTradingTrades(sessionId: string): Promise<PaperTradingTrade[]> {
  const response = await fetch(`${apiBaseUrl}/api/v1/paper-trading/${sessionId}/trades`);
  return handleResponse<PaperTradingTrade[]>(response);
}

/**
 * Obtiene las posiciones abiertas de una sesion
 */
export async function getPaperTradingPositions(sessionId: string): Promise<PaperTradingPosition[]> {
  const response = await fetch(`${apiBaseUrl}/api/v1/paper-trading/${sessionId}/positions`);
  return handleResponse<PaperTradingPosition[]>(response);
}

/**
 * Construye la URL del WebSocket de paper trading
 */
export function getPaperTradingWebSocketUrl(sessionId: string): string {
  const wsUrl = apiBaseUrl.replace('http://', 'ws://').replace('https://', 'wss://');
  return `${wsUrl}/ws/paper-trading/${sessionId}`;
}
