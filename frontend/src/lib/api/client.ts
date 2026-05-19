const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

// ─── Active business profile state (browser-context only) ────────────────────

let _activeProfileId: number = 1;

export function getActiveProfileId(): number {
  return _activeProfileId;
}

export function setActiveProfileId(id: number): void {
  _activeProfileId = id;
}

export class ApiError extends Error {
  readonly status: number;
  readonly body: unknown;
  constructor(status: number, body: unknown, message?: string) {
    super(message ?? `API request failed: ${status}`);
    this.status = status;
    this.body = body;
  }
}

async function request<T>(
  path: string,
  init?: RequestInit & { query?: Record<string, string | number | undefined> },
): Promise<T> {
  const { query, ...rest } = init ?? {};
  const search = query
    ? "?" +
      new URLSearchParams(
        Object.entries(query)
          .filter(([, v]) => v !== undefined)
          .map(([k, v]) => [k, String(v)]),
      ).toString()
    : "";

  const res = await fetch(`${API_BASE_URL}${path}${search}`, {
    ...rest,
    headers: {
      "Content-Type": "application/json",
      "X-Business-Profile-ID": String(_activeProfileId),
      ...(rest.headers ?? {}),
    },
  });

  if (!res.ok) {
    let body: unknown = null;
    try {
      body = await res.json();
    } catch {
      // ignore
    }
    throw new ApiError(res.status, body);
  }
  return (await res.json()) as T;
}

export interface ImportRowError {
  row: number;
  message: string;
}
export interface ImportResult {
  source: string;
  rows_total: number;
  rows_ok: number;
  rows_skipped: number;
  errors: ImportRowError[];
}

export interface HealthResponse {
  status: "ok" | "degraded";
  db: "ok" | "error";
  groq: "ok" | "error" | "skipped";
}

export interface DashboardCounts {
  products: number;
  orders: number;
  order_items: number;
  returns: number;
  reviews: number;
  competitors: number;
}

// ─── Analytics types ──────────────────────────────────────────────────────────

export interface DailySale {
  date: string; // "YYYY-MM-DD"
  total_cents: number;
  order_count: number;
}

export interface CategorySale {
  category: string;
  total_cents: number;
  order_count: number;
}

export interface TopProduct {
  name: string;
  total_quantity: number;
  total_cents: number;
}

export interface RatingPoint {
  rating: number; // 1–5
  count: number;
}

export interface AnalyticsData {
  daily_sales: DailySale[];
  sales_by_category: CategorySale[];
  top_products: TopProduct[];
  rating_distribution: RatingPoint[];
}

// ─── Dashboard KPI types ─────────────────────────────────────────────────────

export interface BereketSkoru {
  finans: number;
  operasyon: number;
  musteri: number;
  buyume: number;
  genel: number;
}

export interface DashboardKPIs {
  period: string;
  total_revenue_cents: number;
  order_count: number;
  avg_basket_cents: number;
  return_rate: number;
  critical_stock_count: number;
  nakit_omru_gun: number;
  bereket: BereketSkoru;
}

// ─── Competitor types ─────────────────────────────────────────────────────────

export interface OurProductSummary {
  id: number;
  name: string;
  category: string;
  scent: string | null;
  materials: string[];
  price_cents: number;
  rating_avg: number | null;
}

export interface CompetitorMatch {
  id: number;
  source_site: string;
  product_name: string;
  price_cents: number;
  scent: string | null;
  materials: string[];
  rating_avg: number | null;
  price_diff_cents: number;
}

export interface CompetitorMatchResult {
  our_product: OurProductSummary;
  competitors: CompetitorMatch[];
}

export interface ProductListItem {
  id: number;
  name: string;
  category: string;
  price_cents: number;
}

export interface ProductRead {
  id: number;
  code: string;
  name: string;
  category: string;
  subcategory: string | null;
  // Faz 2: Kategori-spesifik özellikler artık attributes JSON sözlüğünde
  // (örn: {scent, burn_time_hours, dimensions: {diameter_cm, height_cm}})
  attributes: Record<string, unknown>;
  weight_grams: number | null;
  price_cents: number;
  cost_cents: number;
  currency: string;
  stock_quantity: number;
  materials: string[];
  is_vegan: boolean;
  is_handmade: boolean;
  short_description: string | null;
  long_description: string | null;
  seo_keywords: string[];
  images: string[];
  rating_avg: number | null;
  rating_count: number;
  created_at: string;
  is_active: boolean;
  is_bestseller: boolean;
  tags: string[];
}

export interface ProductListParams {
  limit?: number;
  offset?: number;
  category?: string;
  is_active?: boolean;
  is_bestseller?: boolean;
}

export interface ProductPage {
  items: ProductRead[];
  total: number;
  limit: number;
  offset: number;
}

// ─── Order types ──────────────────────────────────────────────────────────────

export interface OrderItemRead {
  id: number;
  product_id: number;
  product_code: string | null;
  product_name_snapshot: string;
  quantity: number;
  unit_price_cents: number;
  discount_cents: number;
  subtotal_cents: number;
  currency: string;
}

export interface OrderRead {
  id: number;
  external_id: string;
  customer_id: string;
  customer_email: string;
  order_date: string;
  status: string;
  subtotal_cents: number;
  shipping_fee_cents: number;
  discount_code: string | null;
  discount_amount_cents: number;
  total_cents: number;
  currency: string;
  payment_method: string | null;
  cargo_company: string | null;
  tracking_number: string | null;
  delivered_at: string | null;
  shipping_city: string | null;
  shipping_district: string | null;
  items: OrderItemRead[];
}

export interface OrderPage {
  items: OrderRead[];
  total: number;
  limit: number;
  offset: number;
}

export interface OrderStatusCount {
  status: string;
  count: number;
  total_cents: number;
}

export interface OrderSummary {
  total_orders: number;
  counts_by_status: OrderStatusCount[];
  total_revenue_cents: number;
}

export interface OrderListParams {
  status?: string;
  customer_id?: string;
  from_date?: string;
  to_date?: string;
  limit?: number;
  offset?: number;
}

// ─── Review types ─────────────────────────────────────────────────────────────

export interface ReviewRead {
  id: number;
  external_id: string;
  product_id: number;
  product_code: string | null;
  customer_id: string;
  customer_name: string;
  rating: number;
  title: string | null;
  body: string;
  sentiment: string;
  verified_purchase: boolean;
  helpful_votes: number;
  date: string;
  reply_from_seller: string | null;
  complaint_category?: "logistics" | "packaging" | "product" | "service" | "praise" | null;
}

export interface ReviewPage {
  items: ReviewRead[];
  total: number;
  limit: number;
  offset: number;
}

export interface SentimentCount {
  sentiment: string;
  count: number;
}

export interface ReviewSummary {
  total: number;
  avg_rating: number;
  sentiment_counts: SentimentCount[];
  rating_distribution: RatingPoint[];
  reply_rate: number;
  packaging_complaint_count?: number;
  logistics_complaint_count?: number;
  adjusted_rating_avg?: number;
}

export interface ReviewListParams {
  product_id?: number;
  sentiment?: string;
  rating?: number;
  min_rating?: number;
  limit?: number;
  offset?: number;
}

export interface ReviewAiAnalysisResult {
  product_id: number;
  status: "ok" | "insufficient_data";
  review_count: number;
  text: string | null;
  complaint_counts: Record<string, number>;
}

// ─── Stock adjustment ─────────────────────────────────────────────────────────

export interface StockAdjustResponse {
  product_id: number;
  new_stock_quantity: number;
}

// ─── Stock types ──────────────────────────────────────────────────────────────

export interface ProductStockSummary {
  id: number;
  name: string;
  category: string;
  stock_quantity: number;
  daily_velocity: number;
  days_of_supply: number | null;
  is_critical: boolean;
}

export interface CampaignOccasion {
  name: string;
  date: string;
  days_until: number;
}

export interface StockOverview {
  critical: ProductStockSummary[];
  all: ProductStockSummary[];
  upcoming_campaigns: CampaignOccasion[];
}

// ─── Finance types ────────────────────────────────────────────────────────────

export interface FinanceOverview {
  period: string;
  gross_revenue_cents: number;
  refund_total_cents: number;
  net_revenue_cents: number;
  cogs_cents: number;
  gross_profit_cents: number;
  profit_margin: number;
  avg_basket_cents: number;
  order_count: number;
  return_rate: number;
  total_commission_cents?: number;
}

export interface ProductFinanceBreakdownItem {
  product_id: number;
  product_name: string;
  category: string | null;
  units_sold: number;
  gross_revenue_cents: number;
  cogs_cents: number;
  marketplace_commission_cents: number;
  gross_profit_cents: number;
  net_profit_cents: number;
  profit_margin_pct: number;
  status: "yildiz" | "saglikli" | "marji_dusuk" | "zararina";
}

export interface ProductFinanceBreakdown {
  period_label: string;
  total_products_sold: number;
  top_earners: ProductFinanceBreakdownItem[];
  loss_leaders: ProductFinanceBreakdownItem[];
}

// ─── Pricing Recommendation types ────────────────────────────────────────────

export interface PricingRecommendation {
  product_id: number;
  product_name: string;
  current_price_cents: number;
  suggested_price_cents: number;
  change_pct: number; // e.g. +7.0 or -12.5
  action: "increase" | "decrease" | "hold";
  velocity_30d: number;
  stock_quantity: number;
  expected_monthly_revenue_delta_cents: number;
  confidence: number; // 0-1
  rationale: string; // short Turkish explanation
}

export interface PricingRecommendationList {
  increases: PricingRecommendation[];
  decreases: PricingRecommendation[];
  total_expected_gain_cents: number;
  total_expected_savings_cents: number;
}

// ─── Idle Capital types ───────────────────────────────────────────────────────

export interface IdleProduct {
  product_id: number;
  product_name: string;
  category: string | null;
  stock_quantity: number;
  cost_per_unit_cents: number;
  locked_cents: number;
  days_since_last_sale: number; // 9999 = hiç satılmamış
  suggested_discount_pct: number;
}

export interface IdleCapitalSummary {
  total_inventory_value_cents: number;
  slow_movers_locked_cents: number;
  active_inventory_cents: number;
  freshness_ratio: number; // 0–1
  slow_movers: IdleProduct[]; // top 10
  total_sku_count: number;
  slow_sku_count: number;
}

// ─── Marketplace types ────────────────────────────────────────────────────────

export interface MarketplaceAccountRead {
  id: number;
  name: string;
  code: string;
  commission_rate: number;
  color_hex: string;
  logo_url: string | null;
  is_connected: boolean;
  last_sync_at: string;
  listing_count: number;
}

export interface MarketplaceListingRead {
  id: number;
  marketplace_id: number;
  marketplace_name: string;
  marketplace_code: string;
  product_id: number;
  external_listing_id: string;
  listing_price_cents: number;
  listing_stock: number;
  status: string;
  sale_count_30d: number;
  view_count_30d: number;
  last_updated_at: string;
}

export interface MarketplaceTopProduct {
  product_id: number;
  name: string;
  revenue_cents: number;
}

export interface MarketplaceWeakProduct {
  product_id: number;
  name: string;
  sale_count: number;
}

export interface MarketplacePlatformSummary {
  marketplace_id: number;
  name: string;
  code: string;
  color_hex: string;
  commission_rate: number;
  listing_count: number;
  active_count: number;
  total_revenue_cents: number;
  avg_price_cents: number;
  top_products: MarketplaceTopProduct[];
  weak_products: MarketplaceWeakProduct[];
}

export interface MarketplaceOverview {
  platforms: MarketplacePlatformSummary[];
  total_revenue_cents: number;
  total_listings: number;
}

export interface MarketplaceProductComparison {
  product: {
    id: number;
    name: string;
    category: string;
    code: string;
    price_cents: number;
    cost_cents: number;
  };
  listings_by_platform: MarketplaceListingRead[];
  best_platform_code: string;
  worst_platform_code: string;
}

export interface ListingUpdatePayload {
  listing_price_cents?: number;
  listing_stock?: number;
  status?: string;
}

// ─── AI Listing Wizard types ──────────────────────────────────────────────────

export interface ListingGenerateRequest {
  category: string;
  // Faz 2: Tüm kategori-spesifik alanlar (scent, burn_time_hours, skin_type,
  // box_contents, diffuser_lifetime_months, dimensions) attributes içinde.
  attributes?: Record<string, unknown>;
  materials: string[];
  weight_grams?: number;
  is_vegan: boolean;
  is_handmade: boolean;
  target_audience?: string;
  tone_of_voice?: string;
}

export interface ProductCreateRequest {
  code: string;
  name: string;
  category: string;
  subcategory?: string;
  attributes?: Record<string, unknown>;
  weight_grams?: number;
  price_cents: number;
  cost_cents: number;
  stock_quantity: number;
  materials: string[];
  is_vegan: boolean;
  is_handmade: boolean;
  short_description?: string;
  long_description?: string;
  seo_keywords: string[];
  is_bestseller: boolean;
  is_active: boolean;
}

// ─── Forecast types ───────────────────────────────────────────────────────────

export interface ForecastPoint {
  date: string;
  predicted_units: number;
  lower_bound: number;
  upper_bound: number;
}

export interface DemandForecast {
  product_id: number;
  product_name: string;
  horizon_days: number;
  daily_avg_last_30d: number;
  trend_pct: number;
  points: ForecastPoint[];
  total_predicted_units: number;
}

export interface StockoutRiskItem {
  product_id: number;
  name: string;
  category: string;
  current_stock: number;
  daily_velocity: number;
  days_until_stockout: number | null;
  severity: string;
}

export interface StockoutRiskList {
  items: StockoutRiskItem[];
  high_count: number;
  medium_count: number;
}

// ─── Safety Stock types ───────────────────────────────────────────────────────

export interface SafetyStockItem {
  product_id: number;
  product_name: string;
  current_stock: number;
  avg_daily_demand: number;
  std_daily_demand: number;
  safety_stock_units: number;
  reorder_point: number;
  lead_time_days: number;
  service_level: number;
  days_of_supply: number;
  status: "yeterli" | "yakinda_siparis" | "ACIL";
}

export interface SafetyStockList {
  items: SafetyStockItem[];
  lead_time_days: number;
  service_level: number;
}

// ─── Annual Forecast types ─────────────────────────────────────────────────────

export interface MonthlyForecastPoint {
  month: string; // "2026-06"
  seasonality_factor: number;
  forecasted_units: number;
  lower_bound: number;
  upper_bound: number;
}

export interface AnnualForecast {
  product_id: number;
  product_name: string;
  points: MonthlyForecastPoint[];
  annual_total_units: number;
  peak_month: string;
  base_daily_avg: number;
}

export interface CustomerChurnItem {
  customer_id: string;
  customer_email: string;
  total_orders: number;
  total_spent_cents: number;
  days_since_last: number;
  avg_days_between_orders: number;
  predicted_clv_cents: number;
  risk_score: number;
}

export interface CustomerChurnList {
  items: CustomerChurnItem[];
  high_risk_count: number;
}

export interface CashFlowPoint {
  date: string;
  daily_in_cents: number;
  daily_out_cents: number;
  cumulative_cents: number;
  is_danger: boolean;
}

export interface CashFlowProjection {
  horizon_days: number;
  starting_balance_cents: number;
  points: CashFlowPoint[];
  total_in_cents: number;
  total_out_cents: number;
  end_balance_cents: number;
  first_danger_date: string | null;
}

// ─── Bundle Recommendation types ─────────────────────────────────────────────

export interface BundleProductSummary {
  id: number;
  name: string;
  price_cents: number;
  category: string | null;
}

export interface BundleRecommendation {
  products: BundleProductSummary[];
  confidence: number;
  source: "basket" | "categorical";
  co_purchase_count: number;
  avg_bundle_value_cents: number;
  suggested_discount_pct: number;
}

export interface BundleRecommendationList {
  items: BundleRecommendation[];
  basket_pairs_found: number;
  categorical_pairs_used: number;
}

// ─── Chat types ───────────────────────────────────────────────────────────────

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface QuickQuestions {
  items: string[];
}

/** Tool call announced by the v2 chat endpoint while the model is reasoning. */
export interface ChatToolCallFrame {
  id: string;
  name: string;
  args: Record<string, unknown>;
  label: string;
}

/** Tool execution result after the runtime ran the tool the model requested. */
export interface ChatToolResultFrame {
  id: string;
  preview: string;
}

export type ChatStreamFrame =
  | { delta: string }
  | { tool_call: ChatToolCallFrame }
  | { tool_result: ChatToolResultFrame }
  | { done: true; usage: { prompt_tokens: number; completion_tokens: number } }
  | { error: string; code?: string };

/**
 * Async generator that GETs the dashboard summary SSE endpoint and yields
 * parsed JSON frames as they arrive. Same wire format as chatStream.
 *
 * Throws ApiError on non-200 HTTP status before the stream begins.
 */
async function* dashboardSummaryStream(
  period = "30d",
  opts?: { signal?: AbortSignal },
): AsyncGenerator<ChatStreamFrame> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/dashboard/summary?period=${encodeURIComponent(period)}`,
    {
      method: "GET",
      headers: {
        Accept: "text/event-stream",
        "X-Business-Profile-ID": String(_activeProfileId),
      },
      signal: opts?.signal,
    },
  );

  if (!res.ok) {
    let body: unknown = null;
    try {
      body = await res.json();
    } catch {
      // ignore parse error
    }
    throw new ApiError(res.status, body);
  }

  if (!res.body) {
    throw new ApiError(200, null, "Response body is null");
  }

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += value;

      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";

      for (const frame of frames) {
        const trimmed = frame.trim();
        if (!trimmed) continue;

        for (const line of trimmed.split("\n")) {
          if (!line.startsWith("data:")) continue;
          const json = line.slice("data:".length).trim();
          if (!json) continue;
          try {
            yield JSON.parse(json) as ChatStreamFrame;
          } catch {
            // malformed frame — skip
          }
        }
      }
    }

    if (buffer.trim()) {
      for (const line of buffer.split("\n")) {
        if (!line.startsWith("data:")) continue;
        const json = line.slice("data:".length).trim();
        if (!json) continue;
        try {
          yield JSON.parse(json) as ChatStreamFrame;
        } catch {
          // malformed — skip
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

/**
 * Async generator that GETs the competitor strategy SSE endpoint for the given
 * product and yields parsed JSON frames as they arrive.
 *
 * Throws ApiError on non-200 HTTP status before the stream begins.
 */
async function* competitorStrategyStream(
  productId: number,
  opts?: { signal?: AbortSignal },
): AsyncGenerator<ChatStreamFrame> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/competitors/strategy?product_id=${productId}`,
    {
      method: "GET",
      headers: {
        Accept: "text/event-stream",
        "X-Business-Profile-ID": String(_activeProfileId),
      },
      signal: opts?.signal,
    },
  );

  if (!res.ok) {
    let body: unknown = null;
    try {
      body = await res.json();
    } catch {
      // ignore parse error
    }
    throw new ApiError(res.status, body);
  }

  if (!res.body) {
    throw new ApiError(200, null, "Response body is null");
  }

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += value;

      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";

      for (const frame of frames) {
        const trimmed = frame.trim();
        if (!trimmed) continue;

        for (const line of trimmed.split("\n")) {
          if (!line.startsWith("data:")) continue;
          const json = line.slice("data:".length).trim();
          if (!json) continue;
          try {
            yield JSON.parse(json) as ChatStreamFrame;
          } catch {
            // malformed frame — skip
          }
        }
      }
    }

    if (buffer.trim()) {
      for (const line of buffer.split("\n")) {
        if (!line.startsWith("data:")) continue;
        const json = line.slice("data:".length).trim();
        if (!json) continue;
        try {
          yield JSON.parse(json) as ChatStreamFrame;
        } catch {
          // malformed — skip
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

/**
 * Generic POST-based SSE generator. Same buffer/parse semantics as getSseStream
 * but sends a JSON body. Used by endpoints that require POST + SSE (e.g.
 * generate-listing).
 */
async function* postSseStream(
  url: string,
  body: unknown,
  opts?: { signal?: AbortSignal },
): AsyncGenerator<ChatStreamFrame> {
  const res = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      "X-Business-Profile-ID": String(_activeProfileId),
    },
    body: JSON.stringify(body),
    signal: opts?.signal,
  });
  if (!res.ok) {
    let b: unknown = null;
    try {
      b = await res.json();
    } catch {
      // ignore
    }
    throw new ApiError(res.status, b);
  }
  if (!res.body) throw new ApiError(200, null, "Response body is null");
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += value;
      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";
      for (const frame of frames) {
        const trimmed = frame.trim();
        if (!trimmed) continue;
        for (const line of trimmed.split("\n")) {
          if (!line.startsWith("data:")) continue;
          const json = line.slice("data:".length).trim();
          if (!json) continue;
          try {
            yield JSON.parse(json) as ChatStreamFrame;
          } catch {
            // malformed — skip
          }
        }
      }
    }
    if (buffer.trim()) {
      for (const line of buffer.split("\n")) {
        if (!line.startsWith("data:")) continue;
        const json = line.slice("data:".length).trim();
        if (!json) continue;
        try {
          yield JSON.parse(json) as ChatStreamFrame;
        } catch {
          // malformed — skip
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

/**
 * Generic GET-based SSE generator. Same buffer/parse semantics as chatStream.
 * Used by review-reply, stock-campaign, and finance-action endpoints.
 */
async function* getSseStream(
  url: string,
  opts?: { signal?: AbortSignal },
): AsyncGenerator<ChatStreamFrame> {
  const res = await fetch(url, {
    method: "GET",
    headers: {
      Accept: "text/event-stream",
      "X-Business-Profile-ID": String(_activeProfileId),
    },
    signal: opts?.signal,
  });

  if (!res.ok) {
    let body: unknown = null;
    try {
      body = await res.json();
    } catch {
      // ignore
    }
    throw new ApiError(res.status, body);
  }
  if (!res.body) {
    throw new ApiError(200, null, "Response body is null");
  }

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += value;
      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";
      for (const frame of frames) {
        const trimmed = frame.trim();
        if (!trimmed) continue;
        for (const line of trimmed.split("\n")) {
          if (!line.startsWith("data:")) continue;
          const json = line.slice("data:".length).trim();
          if (!json) continue;
          try {
            yield JSON.parse(json) as ChatStreamFrame;
          } catch {
            // skip malformed
          }
        }
      }
    }
    if (buffer.trim()) {
      for (const line of buffer.split("\n")) {
        if (!line.startsWith("data:")) continue;
        const json = line.slice("data:".length).trim();
        if (!json) continue;
        try {
          yield JSON.parse(json) as ChatStreamFrame;
        } catch {
          // skip
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

/**
 * Async generator that POSTs the message history to the SSE chat endpoint and
 * yields parsed JSON frames as they arrive. Handles partial chunks that span
 * two network reads by buffering until the SSE double-newline terminator.
 *
 * Throws ApiError on non-200 HTTP status before the stream begins.
 */
async function* chatStream(
  messages: ChatMessage[],
  opts?: { signal?: AbortSignal },
): AsyncGenerator<ChatStreamFrame> {
  const res = await fetch(`${API_BASE_URL}/api/v1/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Business-Profile-ID": String(_activeProfileId),
    },
    body: JSON.stringify({ messages }),
    signal: opts?.signal,
  });

  if (!res.ok) {
    let body: unknown = null;
    try {
      body = await res.json();
    } catch {
      // ignore parse error
    }
    throw new ApiError(res.status, body);
  }

  if (!res.body) {
    throw new ApiError(200, null, "Response body is null");
  }

  const reader = res.body
    .pipeThrough(new TextDecoderStream())
    .getReader();

  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += value;

      // SSE frames are terminated by \n\n — split on that boundary
      const frames = buffer.split("\n\n");
      // The last element may be an incomplete frame; keep it in the buffer
      buffer = frames.pop() ?? "";

      for (const frame of frames) {
        const trimmed = frame.trim();
        if (!trimmed) continue;

        // Each SSE frame line: "data: <json>"
        for (const line of trimmed.split("\n")) {
          if (!line.startsWith("data:")) continue;
          const json = line.slice("data:".length).trim();
          if (!json) continue;
          try {
            yield JSON.parse(json) as ChatStreamFrame;
          } catch {
            // malformed frame — skip
          }
        }
      }
    }

    // Flush any remaining buffer content after the stream closes
    if (buffer.trim()) {
      for (const line of buffer.split("\n")) {
        if (!line.startsWith("data:")) continue;
        const json = line.slice("data:".length).trim();
        if (!json) continue;
        try {
          yield JSON.parse(json) as ChatStreamFrame;
        } catch {
          // malformed — skip
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

// ─── Business profile + Category types (Faz 1/3) ───────────────────────────────

export interface BusinessProfileRead {
  id: number;
  name: string;
  sector: string;
  category_focus: string[];
  description: string | null;
  founded_year: number | null;
  language: string;
  is_active: boolean;
}

export interface FixedExpenseRead {
  id: number;
  name: string;
  monthly_amount_cents: number;
  currency: string;
  is_active: boolean;
}

export interface BusinessProfileExpenses {
  expenses: FixedExpenseRead[];
  total_monthly_cents: number;
}

export interface CategoryFieldDef {
  key: string;
  label: string;
  type: "string" | "int" | "select" | "textarea";
  options?: string[];
  placeholder?: string;
}

export interface CategoryRead {
  id: number;
  business_profile_id: number;
  name: string;
  schema_definition: { fields?: CategoryFieldDef[] };
  guidance_text: string | null;
}

export async function uploadCsv(file: File, source?: string): Promise<ImportResult> {
  const formData = new FormData();
  formData.append("file", file);
  const url = new URL(`${API_BASE_URL}/api/v1/import/upload`);
  if (source) url.searchParams.set("source", source);
  const resp = await fetch(url.toString(), {
    method: "POST",
    headers: { "X-Business-Profile-ID": String(getActiveProfileId()) },
    body: formData,
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({})) as { detail?: string };
    throw new Error(err.detail ?? `HTTP ${resp.status}`);
  }
  return resp.json() as Promise<ImportResult>;
}

export const api = {
  health: () => request<HealthResponse>("/healthz"),
  businessProfile: {
    get: () => request<BusinessProfileRead>("/api/v1/business-profile"),
    list: () => request<BusinessProfileRead[]>("/api/v1/business-profile/list"),
    expenses: () =>
      request<BusinessProfileExpenses>("/api/v1/business-profile/expenses"),
  },
  categories: {
    list: () => request<CategoryRead[]>("/api/v1/categories"),
  },
  dashboard: {
    counts: () => request<DashboardCounts>("/api/v1/dashboard/counts"),
    kpis: (period = "30d") =>
      request<DashboardKPIs>(`/api/v1/dashboard/kpis?period=${encodeURIComponent(period)}`),
    summaryStream: (
      period = "30d",
      opts?: { signal?: AbortSignal },
    ): AsyncGenerator<ChatStreamFrame> => dashboardSummaryStream(period, opts),
    insightStream: (
      opts?: { signal?: AbortSignal },
    ): AsyncGenerator<ChatStreamFrame> =>
      getSseStream(`${API_BASE_URL}/api/v1/dashboard/insight`, opts),
    bundleRecommendations: (limit = 3) =>
      request<BundleRecommendationList>(
        `/api/v1/dashboard/bundle-recommendations?limit=${limit}`,
      ),
    bundleContentStream: (
      productIds: number[],
      opts?: { signal?: AbortSignal },
    ): AsyncGenerator<ChatStreamFrame> =>
      postSseStream(
        `${API_BASE_URL}/api/v1/dashboard/bundle-content`,
        { product_ids: productIds },
        opts,
      ),
  },
  analytics: {
    get: () => request<AnalyticsData>("/api/v1/analytics"),
  },
  demo: {
    reset: () =>
      request<DashboardCounts>("/api/v1/demo/reset", { method: "POST" }),
  },
  chat: {
    quickQuestions: () =>
      request<QuickQuestions>("/api/v1/chat/quick-questions"),
    stream: (
      messages: ChatMessage[],
      opts?: { signal?: AbortSignal },
    ): AsyncGenerator<ChatStreamFrame> => chatStream(messages, opts),
    streamV2: (
      messages: ChatMessage[],
      opts?: { signal?: AbortSignal },
    ): AsyncGenerator<ChatStreamFrame> =>
      postSseStream(`${API_BASE_URL}/api/v1/chat/v2`, { messages }, opts),
  },
  competitors: {
    matches: (productId: number) =>
      request<CompetitorMatchResult>(
        `/api/v1/competitors/matches?product_id=${productId}`,
      ),
    strategyStream: (
      productId: number,
      opts?: { signal?: AbortSignal },
    ): AsyncGenerator<ChatStreamFrame> =>
      competitorStrategyStream(productId, opts),
  },
  products: {
    list: () =>
      request<{ items: ProductListItem[]; total: number }>(
        "/api/v1/products?limit=100",
      ),
    listFull: (params: ProductListParams = {}) =>
      request<ProductPage>("/api/v1/products", {
        query: {
          ...params,
          is_active: params.is_active === undefined ? undefined : String(params.is_active),
          is_bestseller:
            params.is_bestseller === undefined ? undefined : String(params.is_bestseller),
        },
      }),
    adjustStock: (productId: number, delta: number) =>
      request<StockAdjustResponse>(`/api/v1/products/${productId}/stock`, {
        method: "PATCH",
        body: JSON.stringify({ delta }),
      }),
    generateListingStream: (
      body: ListingGenerateRequest,
      opts?: { signal?: AbortSignal },
    ): AsyncGenerator<ChatStreamFrame> =>
      postSseStream(`${API_BASE_URL}/api/v1/products/generate-listing`, body, opts),
    create: (body: ProductCreateRequest) =>
      request<ProductRead>("/api/v1/products", { method: "POST", body: JSON.stringify(body) }),
  },
  orders: {
    summary: () => request<OrderSummary>("/api/v1/orders/summary"),
    list: (params: OrderListParams = {}) =>
      request<OrderPage>("/api/v1/orders", { query: { ...params } }),
    riskAnalysisStream: (
      orderId: number,
      opts?: { signal?: AbortSignal },
    ): AsyncGenerator<ChatStreamFrame> =>
      getSseStream(`${API_BASE_URL}/api/v1/orders/${orderId}/risk-analysis`, opts),
  },
  reviews: {
    list: (params: ReviewListParams = {}) =>
      request<ReviewPage>("/api/v1/reviews", { query: { ...params } }),
    summary: () => request<ReviewSummary>("/api/v1/reviews/summary"),
    draftReplyStream: (
      reviewId: number,
      opts?: { signal?: AbortSignal },
    ): AsyncGenerator<ChatStreamFrame> =>
      getSseStream(`${API_BASE_URL}/api/v1/reviews/${reviewId}/draft-reply`, opts),
    classifyAll: () =>
      request<{ classified_count: number }>("/api/v1/reviews/classify-all", {
        method: "POST",
      }),
    aiAnalysis: (productId: number) =>
      request<ReviewAiAnalysisResult>(
        `/api/v1/reviews/product/${productId}/ai-analysis`,
      ),
  },
  stock: {
    overview: () => request<StockOverview>("/api/v1/stock/overview"),
    campaignSuggestionStream: (
      occasion: string,
      opts?: { signal?: AbortSignal },
    ): AsyncGenerator<ChatStreamFrame> =>
      getSseStream(
        `${API_BASE_URL}/api/v1/stock/campaign-suggestion?occasion=${encodeURIComponent(occasion)}`,
        opts,
      ),
  },
  finance: {
    overview: (period = "30d") =>
      request<FinanceOverview>(
        `/api/v1/finance/overview?period=${encodeURIComponent(period)}`,
      ),
    actionPlanStream: (
      period = "30d",
      opts?: { signal?: AbortSignal },
    ): AsyncGenerator<ChatStreamFrame> =>
      getSseStream(
        `${API_BASE_URL}/api/v1/finance/action-plan?period=${encodeURIComponent(period)}`,
        opts,
      ),
    productBreakdown: (period = "30d") =>
      request<ProductFinanceBreakdown>(
        `/api/v1/finance/product-breakdown?period=${encodeURIComponent(period)}`,
      ),
    idleCapital: () =>
      request<IdleCapitalSummary>("/api/v1/finance/idle-capital"),
    pricingRecommendations: () =>
      request<PricingRecommendationList>("/api/v1/finance/pricing-recommendations"),
    pricingActionStream: (
      productId: number,
      opts?: { signal?: AbortSignal },
    ): AsyncGenerator<ChatStreamFrame> =>
      getSseStream(
        `${API_BASE_URL}/api/v1/finance/pricing-action?product_id=${productId}`,
        opts,
      ),
  },
  forecast: {
    demand: (productId: number, horizonDays = 30) =>
      request<DemandForecast>(`/api/v1/forecast/demand?product_id=${productId}&horizon_days=${horizonDays}`),
    stockoutRisk: () => request<StockoutRiskList>("/api/v1/forecast/stockout-risk"),
    churnRisk: () => request<CustomerChurnList>("/api/v1/forecast/churn-risk"),
    cashflow: (horizonDays = 60) =>
      request<CashFlowProjection>(`/api/v1/forecast/cashflow?horizon_days=${horizonDays}`),
    briefStream: (opts?: { signal?: AbortSignal }) =>
      getSseStream(`${API_BASE_URL}/api/v1/forecast/brief`, opts),
    safetyStock: () => request<SafetyStockList>("/api/v1/forecast/safety-stock"),
    annual: (productId: number) =>
      request<AnnualForecast>(`/api/v1/forecast/annual?product_id=${productId}`),
  },
  marketplaces: {
    list: () =>
      request<{ items: MarketplaceAccountRead[]; total: number }>(
        "/api/v1/marketplaces",
      ),
    overview: () => request<MarketplaceOverview>("/api/v1/marketplaces/overview"),
    listings: (productId: number) =>
      request<MarketplaceProductComparison>(
        `/api/v1/marketplaces/listings?product_id=${productId}`,
      ),
    optimizeStream: (
      productId: number,
      opts?: { signal?: AbortSignal },
    ): AsyncGenerator<ChatStreamFrame> =>
      getSseStream(
        `${API_BASE_URL}/api/v1/marketplaces/optimize?product_id=${productId}`,
        opts,
      ),
    updateListing: (listingId: number, body: ListingUpdatePayload) =>
      request<{ listing: MarketplaceListingRead }>(
        `/api/v1/marketplaces/listings/${listingId}`,
        { method: "PATCH", body: JSON.stringify(body) },
      ),
  },
  dataImport: {
    sources: () => request<{ source: string; label: string }[]>("/api/v1/import/sources"),
  },
};
