"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api/client";
import { AnnualForecastChart } from "@/components/features/forecast/annual-forecast-chart";
import { cn } from "@/lib/utils";

type ViewMode = "30g" | "12ay";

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
  const labelMap: Record<string, string> = {
    lower_bound: "Alt Sınır",
    upper_bound: "Üst Sınır",
    predicted_units: "Tahmin",
  };
  return (
    <div className="rounded-lg border border-border bg-card p-3 text-xs shadow-md">
      <p className="mb-1.5 font-semibold">{label}</p>
      {payload.map((p) => {
        const name = labelMap[p.name] ?? p.name;
        if (p.name === "lower_bound" || p.name === "upper_bound") return null;
        return (
          <p key={p.name} style={{ color: p.color }} className="leading-5">
            {name}: {Math.round(p.value)} adet
          </p>
        );
      })}
    </div>
  );
}

function SkeletonChart() {
  return (
    <article className="rounded-xl border border-border bg-card p-5">
      <div className="mb-4">
        <div className="h-9 w-48 animate-pulse rounded-md bg-muted/60" />
      </div>
      <div aria-hidden className="h-72 animate-pulse rounded-md bg-muted/60" />
    </article>
  );
}

function ProductSelect({
  value,
  onChange,
}: {
  value: number | null;
  onChange: (id: number) => void;
}) {
  const { data, isLoading } = useQuery({
    queryKey: ["products", "list"],
    queryFn: api.products.list,
    staleTime: 60_000,
  });

  if (isLoading) {
    return (
      <div aria-hidden className="h-9 w-48 animate-pulse rounded-md bg-muted/60" />
    );
  }

  const items = data?.items ?? [];

  return (
    <label className="flex items-center gap-2 text-sm">
      <span className="sr-only">Ürün Seç</span>
      <select
        value={value ?? ""}
        onChange={(e) => onChange(Number(e.target.value))}
        className="rounded-md border border-border bg-card px-3 py-1.5 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        aria-label="Talep tahmini için ürün seç"
      >
        {items.map((p) => (
          <option key={p.id} value={p.id}>
            {p.name}
          </option>
        ))}
      </select>
    </label>
  );
}

export function DemandForecastChart() {
  const [selectedProductId, setSelectedProductId] = useState<number | null>(null);
  const [viewMode, setViewMode] = useState<ViewMode>("30g");

  // Resolve the first product id when product list loads
  const { data: productList } = useQuery({
    queryKey: ["products", "list"],
    queryFn: api.products.list,
    staleTime: 60_000,
  });

  const productId =
    selectedProductId ??
    (productList?.items && productList.items.length > 0
      ? productList.items[0].id
      : null);

  const { data, isLoading, isError } = useQuery({
    queryKey: ["forecast", "demand", productId],
    queryFn: () => api.forecast.demand(productId!, 30),
    staleTime: 30_000,
    enabled: productId !== null && viewMode === "30g",
  });

  if ((isLoading || productId === null) && viewMode === "30g") {
    return <SkeletonChart />;
  }

  const tickFormatter = (date: string, index: number) =>
    index % 5 === 0 ? date : "";

  const trendSign = data && data.trend_pct > 0 ? "+" : "";

  return (
    <div className="space-y-4">
      {/* Shared header: title + controls row */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h3 className="text-sm font-semibold">Talep Tahmini</h3>
          <p className="text-xs text-muted-foreground">
            Ürün satış hızı, trend ve sezonsallık temelli projeksiyon.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {/* 30g / 12ay toggle */}
          <div
            role="group"
            aria-label="Tahmin periyodu seç"
            className="flex rounded-lg border border-border bg-muted/40 p-0.5"
          >
            {(["30g", "12ay"] as ViewMode[]).map((mode) => (
              <button
                key={mode}
                type="button"
                onClick={() => setViewMode(mode)}
                aria-pressed={viewMode === mode}
                className={cn(
                  "rounded-md px-3 py-1 text-xs font-medium transition",
                  viewMode === mode
                    ? "bg-card text-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground",
                )}
              >
                {mode === "30g" ? "30 Gün" : "12 Ay"}
              </button>
            ))}
          </div>

          <ProductSelect
            value={productId}
            onChange={(id) => setSelectedProductId(id)}
          />
        </div>
      </div>

      {/* 12-ay mode — delegate entirely to AnnualForecastChart */}
      {viewMode === "12ay" && productId !== null && (
        <AnnualForecastChart productId={productId} />
      )}

      {/* 30-gün mode */}
      {viewMode === "30g" && (
        <article className="rounded-xl border border-border bg-card p-5">
          {isError && (
            <p role="alert" className="text-sm text-destructive">
              Talep tahmini yüklenirken hata oluştu.
            </p>
          )}

          {data && (
            <>
              <div className="h-72" aria-label={`${data.product_name} 30 günlük talep tahmini`}>
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart
                    data={data.points}
                    margin={{ top: 4, right: 16, left: 8, bottom: 4 }}
                  >
                    <defs>
                      <linearGradient id="bandFill" x1="0" y1="0" x2="0" y2="1">
                        <stop
                          offset="5%"
                          stopColor="hsl(var(--primary))"
                          stopOpacity={0.15}
                        />
                        <stop
                          offset="95%"
                          stopColor="hsl(var(--primary))"
                          stopOpacity={0.02}
                        />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
                    <XAxis
                      dataKey="date"
                      tick={{ fontSize: 11 }}
                      tickFormatter={tickFormatter}
                      interval={0}
                    />
                    <YAxis
                      tick={{ fontSize: 11 }}
                      label={{
                        value: "Günlük tahmin (adet)",
                        angle: -90,
                        position: "insideLeft",
                        offset: 10,
                        style: { fontSize: 11, fill: "hsl(var(--muted-foreground))" },
                      }}
                      width={80}
                    />
                    <Tooltip content={<CustomTooltip />} />

                    {/* Lower bound — transparent fill base */}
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
                    {/* Upper bound stacked — creates the confidence band */}
                    <Area
                      type="monotone"
                      dataKey="upper_bound"
                      stroke="none"
                      fill="url(#bandFill)"
                      strokeWidth={0}
                      legendType="none"
                      activeDot={false}
                      isAnimationActive={false}
                    />
                    {/* Predicted line */}
                    <Area
                      type="monotone"
                      dataKey="predicted_units"
                      stroke="hsl(var(--primary))"
                      strokeWidth={2.5}
                      fill="transparent"
                      dot={false}
                      activeDot={{ r: 4 }}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>

              <div className="mt-4 grid grid-cols-3 gap-4 border-t border-border pt-4">
                <div className="flex flex-col gap-0.5">
                  <span className="text-xs text-muted-foreground">
                    30g Tahmini Satış (Toplam)
                  </span>
                  <span className="text-sm font-semibold tabular-nums">
                    {Math.round(data.total_predicted_units)} adet
                  </span>
                </div>
                <div className="flex flex-col gap-0.5">
                  <span className="text-xs text-muted-foreground">
                    Günlük Ortalama (Son 30g)
                  </span>
                  <span className="text-sm font-semibold tabular-nums">
                    {data.daily_avg_last_30d.toFixed(1)} adet/gün
                  </span>
                </div>
                <div className="flex flex-col gap-0.5">
                  <span className="text-xs text-muted-foreground">
                    Trend (% Son 30g vs Önceki)
                  </span>
                  <span
                    className={`text-sm font-semibold tabular-nums ${
                      data.trend_pct > 0
                        ? "text-emerald-600 dark:text-emerald-400"
                        : data.trend_pct < 0
                        ? "text-red-600 dark:text-red-400"
                        : ""
                    }`}
                  >
                    {trendSign}
                    {data.trend_pct.toFixed(1)}%
                  </span>
                </div>
              </div>
            </>
          )}
        </article>
      )}
    </div>
  );
}
