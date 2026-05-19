"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, type MonthlyForecastPoint } from "@/lib/api/client";

// ─── Helpers ──────────────────────────────────────────────────────────────────

const TR_SHORT_MONTHS: Record<number, string> = {
  1: "Oca",
  2: "Şub",
  3: "Mar",
  4: "Nis",
  5: "May",
  6: "Haz",
  7: "Tem",
  8: "Ağu",
  9: "Eyl",
  10: "Eki",
  11: "Kas",
  12: "Ara",
};

/** "2026-06" → "Haz 26" */
function formatMonth(ym: string): string {
  const [yearStr, monthStr] = ym.split("-");
  const month = parseInt(monthStr ?? "1", 10);
  const year = parseInt(yearStr ?? "2026", 10) % 100;
  const label = TR_SHORT_MONTHS[month] ?? monthStr;
  return `${label} ${year.toString().padStart(2, "0")}`;
}

/** Winter months: November, December, January */
function isWinterMonth(ym: string): boolean {
  const month = parseInt(ym.split("-")[1] ?? "0", 10);
  return month === 11 || month === 12 || month === 1;
}

// ─── Tooltip ──────────────────────────────────────────────────────────────────

interface TooltipPayloadItem {
  name: string;
  value: number;
  color: string;
}

interface CustomTooltipProps {
  active?: boolean;
  label?: string;
  payload?: TooltipPayloadItem[];
}

function CustomTooltip({ active, label, payload }: CustomTooltipProps) {
  if (!active || !payload || payload.length === 0) return null;

  const forecast = payload.find((p) => p.name === "forecasted_units");
  const lower = payload.find((p) => p.name === "lower_bound");
  const upper = payload.find((p) => p.name === "upper_bound");

  return (
    <div className="rounded-lg border border-border bg-card p-3 text-xs shadow-md">
      <p className="mb-1.5 font-semibold">{label}</p>
      {forecast && (
        <p style={{ color: forecast.color }} className="leading-5">
          Tahmini Satış: {Math.round(forecast.value)} adet
        </p>
      )}
      {lower && upper && (
        <p className="leading-5 text-muted-foreground">
          Aralık: {Math.round(lower.value)} – {Math.round(lower.value + upper.value)} adet
        </p>
      )}
    </div>
  );
}

// ─── Skeleton ─────────────────────────────────────────────────────────────────

function SkeletonChart({ label }: { label?: string }) {
  return (
    <article className="rounded-xl border border-border bg-card p-5">
      <div className="mb-4 space-y-1.5">
        <div className="h-5 w-72 animate-pulse rounded-md bg-muted/60" />
        <div className="h-3 w-40 animate-pulse rounded-md bg-muted/60" />
      </div>
      <div
        aria-label={label ? `${label} yükleniyor` : "Grafik yükleniyor"}
        aria-busy="true"
        className="h-72 animate-pulse rounded-md bg-muted/60"
      />
    </article>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────

interface Props {
  productId: number;
}

export function AnnualForecastChart({ productId }: Props) {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["forecast", "annual", productId],
    queryFn: () => api.forecast.annual(productId),
    staleTime: 60_000,
    enabled: productId > 0,
  });

  if (isLoading || productId <= 0) {
    return <SkeletonChart label="12 aylık tahmin" />;
  }

  if (isError) {
    return (
      <article className="rounded-xl border border-border bg-card p-5">
        <p role="alert" className="text-sm text-destructive">
          12 aylık tahmin yüklenirken hata oluştu.
        </p>
      </article>
    );
  }

  if (!data) return null;

  // Build chart-friendly rows: lower_bound stays as raw value;
  // upper_bound is stored as the delta so recharts stacking works correctly.
  const chartData = data.points.map((pt: MonthlyForecastPoint) => ({
    month: formatMonth(pt.month),
    rawMonth: pt.month,
    lower_bound: pt.lower_bound,
    upper_bound: pt.upper_bound - pt.lower_bound, // stacked delta
    forecasted_units: pt.forecasted_units,
    seasonality_factor: pt.seasonality_factor,
  }));

  // Winter shading: group consecutive winter months into [start, end] pairs.
  // We mark each point and find contiguous runs.
  const winterRanges: Array<{ x1: string; x2: string }> = [];
  let winterStart: string | null = null;
  let prevLabel: string | null = null;
  data.points.forEach((pt, idx) => {
    const label = formatMonth(pt.month);
    if (isWinterMonth(pt.month)) {
      if (winterStart === null) winterStart = label;
    } else {
      if (winterStart !== null && prevLabel !== null) {
        winterRanges.push({ x1: winterStart, x2: prevLabel });
        winterStart = null;
      }
    }
    prevLabel = label;
    // close any open range at the end
    if (idx === data.points.length - 1 && winterStart !== null && prevLabel !== null) {
      winterRanges.push({ x1: winterStart, x2: prevLabel });
    }
  });

  const peakLabel = formatMonth(data.peak_month);

  return (
    <article className="rounded-xl border border-border bg-card p-5">
      <header className="mb-4">
        <h3 className="text-sm font-semibold">
          {data.product_name} — 12 Aylık Talep Tahmini
        </h3>
        <p className="mt-0.5 text-xs text-muted-foreground">
          Sezonsallık faktörü ve tarihsel ortalama temelli projeksiyon.
        </p>
      </header>

      <div
        className="h-72"
        aria-label={`${data.product_name} 12 aylık talep tahmini grafiği`}
      >
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart
            data={chartData}
            margin={{ top: 8, right: 16, left: 8, bottom: 4 }}
          >
            <defs>
              <linearGradient id="annualBandFill" x1="0" y1="0" x2="0" y2="1">
                <stop
                  offset="5%"
                  stopColor="hsl(var(--primary))"
                  stopOpacity={0.18}
                />
                <stop
                  offset="95%"
                  stopColor="hsl(var(--primary))"
                  stopOpacity={0.03}
                />
              </linearGradient>
            </defs>

            <CartesianGrid strokeDasharray="3 3" className="stroke-border" />

            <XAxis
              dataKey="month"
              tick={{ fontSize: 11 }}
              interval={0}
              angle={-30}
              textAnchor="end"
              height={48}
            />
            <YAxis
              tick={{ fontSize: 11 }}
              label={{
                value: "Aylık tahmin (adet)",
                angle: -90,
                position: "insideLeft",
                offset: 10,
                style: {
                  fontSize: 11,
                  fill: "hsl(var(--muted-foreground))",
                },
              }}
              width={80}
            />

            <Tooltip content={<CustomTooltip />} />

            {/* Winter shading */}
            {winterRanges.map((r, i) => (
              <ReferenceArea
                key={`winter-${i}`}
                x1={r.x1}
                x2={r.x2}
                fill="hsl(var(--muted))"
                fillOpacity={0.4}
                strokeOpacity={0}
                label={{
                  value: "Kış",
                  position: "insideTopLeft",
                  style: { fontSize: 10, fill: "hsl(var(--muted-foreground))" },
                }}
              />
            ))}

            {/* Peak month vertical reference line */}
            <ReferenceLine
              x={peakLabel}
              stroke="hsl(var(--primary))"
              strokeDasharray="4 2"
              strokeWidth={1.5}
              label={{
                value: "Zirve",
                position: "top",
                style: {
                  fontSize: 10,
                  fill: "hsl(var(--primary))",
                  fontWeight: 600,
                },
              }}
            />

            {/* Lower bound — transparent base to anchor the band */}
            <Area
              type="monotone"
              dataKey="lower_bound"
              stroke="none"
              fill="transparent"
              strokeWidth={0}
              legendType="none"
              activeDot={false}
              isAnimationActive={false}
            />

            {/* Upper bound — stacked delta creates the confidence band */}
            <Area
              type="monotone"
              dataKey="upper_bound"
              stroke="none"
              fill="url(#annualBandFill)"
              strokeWidth={0}
              legendType="none"
              activeDot={false}
              isAnimationActive={false}
            />

            {/* Forecast line */}
            <Area
              type="monotone"
              dataKey="forecasted_units"
              stroke="hsl(var(--primary))"
              strokeWidth={2.5}
              fill="transparent"
              dot={false}
              activeDot={{ r: 4 }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      <footer className="mt-4 flex flex-wrap items-center justify-between gap-4 border-t border-border pt-4 text-xs text-muted-foreground">
        <span>
          Yıllık toplam:{" "}
          <strong className="text-foreground tabular-nums">
            {Math.round(data.annual_total_units).toLocaleString("tr-TR")} adet
          </strong>
        </span>
        <span>
          Günlük baz ort.:{" "}
          <strong className="text-foreground tabular-nums">
            {data.base_daily_avg.toFixed(1)} adet/gün
          </strong>
        </span>
        <span>
          Zirve ay:{" "}
          <strong className="text-foreground">{peakLabel}</strong>
        </span>
      </footer>
    </article>
  );
}
