"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api/client";
import { formatTRY } from "@/lib/utils";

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
    daily_in_cents: "Günlük Gelir",
    daily_out_cents: "Günlük Gider",
    cumulative_cents: "Kümülatif",
  };
  return (
    <div className="rounded-lg border border-border bg-card p-3 text-xs shadow-md">
      <p className="mb-1.5 font-semibold">{label}</p>
      {payload.map((p) => (
        <p key={p.name} style={{ color: p.color }} className="leading-5">
          {labelMap[p.name] ?? p.name}: {formatTRY(p.value)}
        </p>
      ))}
    </div>
  );
}

function SkeletonChart() {
  return (
    <article className="rounded-xl border border-border bg-card p-5">
      <div aria-hidden className="h-72 animate-pulse rounded-md bg-muted/60" />
    </article>
  );
}

export function CashFlowForecastChart() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["forecast", "cashflow"],
    queryFn: () => api.forecast.cashflow(60),
    staleTime: 30_000,
  });

  if (isLoading) return <SkeletonChart />;

  if (isError) {
    return (
      <article className="rounded-xl border border-border bg-card p-5">
        <p className="text-sm text-destructive">
          Nakit akışı verisi yüklenirken hata oluştu.
        </p>
      </article>
    );
  }

  if (!data) return null;

  const dangerThreshold = data.starting_balance_cents * 0.2;

  // Show every 5th date label
  const tickFormatter = (date: string, index: number) =>
    index % 5 === 0 ? date : "";

  const stats = [
    {
      label: "Başlangıç Bakiyesi",
      value: formatTRY(data.starting_balance_cents),
    },
    {
      label: "Tahmini Gelir (60g)",
      value: formatTRY(data.total_in_cents),
      cls: "text-emerald-600 dark:text-emerald-400",
    },
    {
      label: "Tahmini Bakiye (60g Sonu)",
      value: formatTRY(data.end_balance_cents),
      cls:
        data.end_balance_cents < dangerThreshold
          ? "text-red-600 dark:text-red-400"
          : "text-foreground",
    },
  ];

  return (
    <article className="rounded-xl border border-border bg-card p-5">
      <header className="mb-4">
        <h3 className="text-sm font-semibold">60 Günlük Nakit Akışı Projeksiyonu</h3>
        <p className="text-xs text-muted-foreground">
          Mevcut bakiye ve günlük gelir/gider tahmini.
        </p>
      </header>

      {data.first_danger_date && (
        <div
          role="alert"
          className="mb-4 flex items-center gap-2 rounded-lg border border-amber-300 bg-amber-50 px-4 py-2 text-sm text-amber-900 dark:border-amber-700 dark:bg-amber-950 dark:text-amber-100"
        >
          <span aria-hidden>&#9888;</span>
          <span>
            Bakiyeniz{" "}
            <strong>{data.first_danger_date}</strong> tarihinde tehlike sınırına
            düşebilir.
          </span>
        </div>
      )}

      <div className="h-72" aria-label="60 günlük nakit akışı grafiği">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart
            data={data.points}
            margin={{ top: 4, right: 16, left: 8, bottom: 4 }}
          >
            <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
            <XAxis
              dataKey="date"
              tick={{ fontSize: 11 }}
              tickFormatter={tickFormatter}
              interval={0}
            />
            <YAxis
              tick={{ fontSize: 11 }}
              tickFormatter={(v) => formatTRY(Number(v))}
              width={90}
            />
            <Tooltip content={<CustomTooltip />} />

            <ReferenceLine
              y={dangerThreshold}
              stroke="#ef4444"
              strokeDasharray="4 4"
              label={{
                value: "Tehlike Sınırı",
                position: "insideTopRight",
                fontSize: 11,
                fill: "#ef4444",
              }}
            />

            {data.first_danger_date && (
              <ReferenceArea
                x1={data.first_danger_date}
                fill="#ef4444"
                fillOpacity={0.06}
              />
            )}

            <Bar
              dataKey="daily_in_cents"
              name="daily_in_cents"
              fill="#10b981"
              radius={[2, 2, 0, 0]}
              maxBarSize={12}
            />
            <Bar
              dataKey="daily_out_cents"
              name="daily_out_cents"
              fill="#ef4444"
              radius={[2, 2, 0, 0]}
              maxBarSize={12}
            />
            <Line
              type="monotone"
              dataKey="cumulative_cents"
              name="cumulative_cents"
              stroke="hsl(var(--primary))"
              strokeWidth={2.5}
              dot={false}
              activeDot={{ r: 4 }}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <div className="mt-4 grid grid-cols-3 gap-4 border-t border-border pt-4">
        {stats.map((s) => (
          <div key={s.label} className="flex flex-col gap-0.5">
            <span className="text-xs text-muted-foreground">{s.label}</span>
            <span className={`text-sm font-semibold tabular-nums ${s.cls ?? ""}`}>
              {s.value}
            </span>
          </div>
        ))}
      </div>
    </article>
  );
}
