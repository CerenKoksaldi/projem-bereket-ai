"use client";

import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { formatTRY } from "@/lib/utils";
import { useActiveProfile } from "@/contexts/business-profile-context";

export interface SalesTrendChartProps {
  isLoading?: boolean;
}

const TURKISH_MONTHS = [
  "", "Oca", "Şub", "Mar", "Nis", "May", "Haz",
  "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara",
];

function shortDate(iso: string): string {
  const parts = iso.split("-");
  const month = parseInt(parts[1] ?? "1", 10);
  const day = parseInt(parts[2] ?? "1", 10);
  return `${day} ${TURKISH_MONTHS[month] ?? ""}`;
}

function ChartSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="animate-pulse rounded-xl border border-border bg-card p-5"
    >
      <div className="mb-3 h-4 w-36 rounded-md bg-muted" />
      <div className="h-[200px] rounded-md bg-muted" />
    </div>
  );
}

function formatYAxis(value: number): string {
  if (value >= 1000) return `${(value / 1000).toFixed(0)}k ₺`;
  return `${value} ₺`;
}

interface TooltipPayloadEntry {
  value: number;
}

interface CustomTooltipProps {
  active?: boolean;
  payload?: TooltipPayloadEntry[];
  label?: string;
}

function CustomTooltip({ active, payload, label }: CustomTooltipProps) {
  if (!active || !payload?.length) return null;
  const value = payload[0]?.value ?? 0;
  return (
    <div className="rounded-lg border border-border bg-popover px-3 py-2 text-sm shadow-md">
      <p className="font-medium text-foreground">{label}</p>
      <p className="text-muted-foreground">{formatTRY(value * 100)}</p>
    </div>
  );
}

export function SalesTrendChart({ isLoading: externalLoading }: SalesTrendChartProps) {
  const { activeProfileId } = useActiveProfile();
  const { data, isLoading: queryLoading, isError } = useQuery({
    queryKey: ["analytics", activeProfileId],
    queryFn: () => api.analytics.get(),
    staleTime: 60_000,
  });

  const isLoading = externalLoading ?? queryLoading;

  if (isLoading) {
    return <ChartSkeleton />;
  }

  if (isError || !data) {
    return (
      <div
        role="alert"
        className="rounded-xl border border-destructive/30 bg-destructive/5 p-5 flex items-center justify-center h-[260px]"
      >
        <p className="text-sm text-destructive">Satış trendi yüklenemedi.</p>
      </div>
    );
  }

  const points = data.daily_sales.map((d) => ({
    date: shortDate(d.date),
    ciro: Math.round(d.total_cents / 100),
  }));

  if (points.length === 0) {
    return (
      <div className="rounded-xl border border-border bg-card p-5 flex items-center justify-center h-[260px]">
        <p className="text-sm text-muted-foreground">Henüz satış verisi yok.</p>
      </div>
    );
  }

  return (
    <article className="rounded-xl border border-border bg-card p-5">
      <h3 className="mb-3 text-sm font-semibold text-foreground">Günlük Satış Trendi</h3>
      <div className="h-[200px]" aria-label="Günlük satış trendi grafiği">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={points} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="salesGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="hsl(var(--primary))" stopOpacity={0.2} />
                <stop offset="95%" stopColor="hsl(var(--primary))" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid
              strokeDasharray="3 3"
              stroke="hsl(var(--border))"
              vertical={false}
            />
            <XAxis
              dataKey="date"
              tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }}
              tickLine={false}
              axisLine={false}
              interval="preserveStartEnd"
            />
            <YAxis
              tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }}
              tickFormatter={formatYAxis}
              tickLine={false}
              axisLine={false}
              width={52}
            />
            <Tooltip content={<CustomTooltip />} />
            <Area
              type="monotone"
              dataKey="ciro"
              stroke="hsl(var(--primary))"
              strokeWidth={2}
              fill="url(#salesGradient)"
              dot={false}
              activeDot={{ r: 4, fill: "hsl(var(--primary))" }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </article>
  );
}
