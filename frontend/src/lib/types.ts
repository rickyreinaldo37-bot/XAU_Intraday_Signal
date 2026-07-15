// API types mirroring the backend Pydantic schemas.

export interface PriceQuote {
  price: number;
  change: number | null;
  change_percent: number | null;
  ts: number;
  symbol: string;
  source: string;
}

export interface Candle {
  ts: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface CandleSeries {
  timeframe: string;
  symbol: string;
  source: string;
  candles: Candle[];
}

export interface TrendAssessment {
  direction: "up" | "down" | "sideways";
  strength: number;
  structure: string;
  ema_fast: number | null;
  ema_slow: number | null;
  evidence: string[];
}

export interface Level {
  price: number;
  kind: "support" | "resistance";
  touches: number;
  strength: number;
  last_touch_ts: number;
}

export interface StructureEvent {
  kind: "BOS" | "CHoCH";
  direction: "bullish" | "bearish";
  index: number;
  ts: number;
  price: number;
}

export interface OrderBlock {
  kind: "bullish" | "bearish";
  index: number;
  ts: number;
  top: number;
  bottom: number;
  strength: number;
  mitigated: boolean;
  invalidated: boolean;
}

export interface FairValueGap {
  kind: "bullish" | "bearish";
  index: number;
  ts: number;
  top: number;
  bottom: number;
  filled: boolean;
}

export interface SwingPoint {
  index: number;
  ts: number;
  price: number;
  kind: "high" | "low";
}

export interface IndicatorSnapshot {
  rsi: number | null;
  macd: number | null;
  macd_signal: number | null;
  macd_hist: number | null;
  atr: number | null;
  ema_fast: number | null;
  ema_slow: number | null;
}

export interface TechnicalSummary {
  timeframe: string;
  as_of_ts: number;
  last_price: number;
  trend: TrendAssessment;
  levels: Level[];
  structure_events: StructureEvent[];
  order_blocks: OrderBlock[];
  fvgs: FairValueGap[];
  swings: SwingPoint[];
  indicators: IndicatorSnapshot;
}

export type Impact = "high" | "medium" | "low" | "none";

export interface EconomicEvent {
  title: string;
  country: string;
  ts: number;
  impact: Impact;
  actual: string | null;
  forecast: string | null;
  previous: string | null;
  source: string;
}

export interface CalendarResponse {
  events: EconomicEvent[];
  source: string;
  window_hours_back: number;
  window_hours_forward: number;
}

export interface FedWatchOutlook {
  meeting_date: string;
  days_to_meeting: number;
  current_target_range: string;
  probabilities: Record<string, number>;
  expected_move_bps: number;
  implied_post_meeting_rate: number | null;
  source: string;
  as_of_ts: number;
  note: string;
}

export interface NewsItem {
  title: string;
  url: string;
  source: string;
  ts: number;
  risk_score: number;
  matched_keywords: string[];
}

export interface NewsResponse {
  items: NewsItem[];
  risk_index: number;
  source: string;
}

export type Bias = "bullish" | "bearish" | "neutral";

export interface PillarScore {
  name: "technical" | "fed" | "macro" | "news";
  score: number;
  weight: number;
  coverage: number;
  evidence: string[];
}

export interface SignalResult {
  ts: number;
  bias: Bias;
  confidence: number;
  overall_score: number;
  pillars: PillarScore[];
  warnings: string[];
  narrative: string;
  narrative_source: "llm" | "template";
  price: number | null;
  disclaimer: string;
}

export interface SignalHistoryPoint {
  ts: string;
  bias: Bias;
  confidence: number;
  overall_score: number;
  price: number | null;
}

export interface PlanSuggestion {
  stance: "long" | "short" | "stand_aside";
  entry: number | null;
  stop_loss: number | null;
  take_profit_1: number | null;
  take_profit_2: number | null;
  rr_ratio: number | null;
  size_lots: number | null;
  risk_amount: number | null;
  rationale: string[];
  bias: string;
  confidence: number;
}

export interface TradePlan {
  id: number;
  created_at: string;
  status: "planned" | "active" | "done" | "cancelled";
  direction: "long" | "short";
  entry: number;
  stop_loss: number;
  take_profit_1: number;
  take_profit_2: number | null;
  size_lots: number | null;
  risk_amount: number | null;
  rr_ratio: number | null;
  rationale: string;
  signal_bias: string | null;
  signal_confidence: number | null;
}

export interface JournalEntry {
  id: number;
  created_at: string;
  opened_at: string;
  closed_at: string | null;
  direction: "long" | "short";
  entry: number;
  exit: number | null;
  stop_loss: number | null;
  size_lots: number | null;
  pnl: number | null;
  r_multiple: number | null;
  setup: string;
  tags: string;
  notes: string;
  signal_bias: string | null;
  signal_confidence: number | null;
}

export interface JournalStats {
  total_trades: number;
  closed_trades: number;
  wins: number;
  losses: number;
  win_rate: number | null;
  total_pnl: number;
  avg_r: number | null;
  expectancy_r: number | null;
  profit_factor: number | null;
  max_drawdown_r: number | null;
  equity_curve_r: number[];
}

export interface UserSettings {
  weight_technical: number;
  weight_fed: number;
  weight_macro: number;
  weight_news: number;
  confidence_threshold: number;
  account_size: number;
  risk_percent: number;
  default_timeframe: string;
}

export interface ProviderInfo {
  price_provider: string;
  calendar_provider: string;
  fedwatch_provider: string;
  news_provider: string;
  llm_provider: string;
  llm_configured: boolean;
  symbol: string;
}

export interface OutlookScenario {
  name: "Base" | "Bull" | "Bear";
  probability: number;
  price_low: number;
  price_high: number;
  drivers: string[];
  invalidation: string | null;
}

export interface OutlookDeliveryResult {
  channel: string;
  ok: boolean;
  detail: string;
}

export interface OutlookEvidenceLite {
  as_of_ts: number;
  as_of_date: string;
  scenarios: OutlookScenario[];
  warnings: string[];
  signal: SignalResult | null;
  data_sources: Record<string, string>;
}

export interface DailyOutlook {
  id: number | null;
  date: string;
  generated_at: string;
  title: string;
  markdown: string;
  writer_source: "llm" | "template";
  trigger: string;
  evidence: OutlookEvidenceLite | null;
  deliveries: OutlookDeliveryResult[];
}

export interface OutlookSummary {
  id: number;
  date: string;
  generated_at: string;
  title: string;
  writer_source: string;
  trigger: string;
}

export interface OutlookStatus {
  scheduler_enabled: boolean;
  next_run_utc: string | null;
  hour_utc: number;
  minute_utc: number;
  weekdays_only: boolean;
  channels: string[];
  last_outlook_date: string | null;
}
