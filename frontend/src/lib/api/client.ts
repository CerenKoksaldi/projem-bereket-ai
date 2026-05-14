const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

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

// ─── Chat types ───────────────────────────────────────────────────────────────

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface QuickQuestions {
  items: string[];
}

export type ChatStreamFrame =
  | { delta: string }
  | { done: true; usage: { prompt_tokens: number; completion_tokens: number } }
  | { error: string };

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
      headers: { Accept: "text/event-stream" },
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
      headers: { Accept: "text/event-stream" },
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
    headers: { "Content-Type": "application/json" },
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

export const api = {
  health: () => request<HealthResponse>("/healthz"),
  dashboard: {
    counts: () => request<DashboardCounts>("/api/v1/dashboard/counts"),
    kpis: (period = "30d") =>
      request<DashboardKPIs>(`/api/v1/dashboard/kpis?period=${encodeURIComponent(period)}`),
    summaryStream: (
      period = "30d",
      opts?: { signal?: AbortSignal },
    ): AsyncGenerator<ChatStreamFrame> => dashboardSummaryStream(period, opts),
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
  },
};
