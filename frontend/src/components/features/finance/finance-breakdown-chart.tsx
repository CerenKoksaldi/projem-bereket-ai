"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api/client";
import { InfoTooltip } from "@/components/ui/info-tooltip";
import { formatTRY } from "@/lib/utils";
import type { FinancePeriod } from "./period-selector";
import { useActiveProfile } from "@/contexts/business-profile-context";

interface Props {
  period: FinancePeriod;
}

const COLORS = [
  "hsl(var(--primary))",
  "#ef4444", // red — refunds
  "#f59e0b", // amber — COGS
  "#10b981", // emerald — profit
];

export function FinanceBreakdownChart({ period }: Props) {
  const { activeProfileId } = useActiveProfile();
  const { data, isLoading } = useQuery({
    queryKey: ["finance", "overview", period, activeProfileId],
    queryFn: () => api.finance.overview(period),
    staleTime: 30_000,
  });

  if (isLoading) {
    return (
      <article className="rounded-xl border border-border bg-card p-5">
        <div aria-hidden className="h-72 animate-pulse rounded-md bg-muted/60" />
      </article>
    );
  }

  if (!data) return null;

  const chartData = [
    { name: "Brüt Ciro", value: data.gross_revenue_cents / 100 },
    { name: "İadeler", value: data.refund_total_cents / 100 },
    { name: "Maliyet", value: data.cogs_cents / 100 },
    { name: "Brüt Kâr", value: data.gross_profit_cents / 100 },
  ];

  return (
    <article className="rounded-xl border border-border bg-card p-5">
      <header className="mb-4">
        <h3 className="flex items-center gap-1 text-sm font-semibold">
          Gelir Akışı Kırılımı
          <InfoTooltip
            ariaLabel="Gelir Akışı Kırılımı açıklaması"
            content="Brüt cirodan brüt kâra kadar gelir akışının bileşenleri: iadeler ve maliyet düşülerek kâr hesaplanır."
          />
        </h3>
        <p className="text-xs text-muted-foreground">
          Brüt cirodan kâra giden yolu gör.
        </p>
      </header>
      <div className="h-72" aria-label="Finans kırılım grafiği">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
            <XAxis dataKey="name" tick={{ fontSize: 12 }} />
            <YAxis
              tick={{ fontSize: 12 }}
              tickFormatter={(v) => formatTRY(Number(v) * 100)}
            />
            <Tooltip
              cursor={{ fill: "rgba(0,0,0,0.04)" }}
              formatter={(v) => [formatTRY((Number(v) || 0) * 100), "Tutar"]}
            />
            <Bar dataKey="value" radius={[6, 6, 0, 0]}>
              {chartData.map((_, i) => (
                <Cell key={i} fill={COLORS[i]} />
              ))}
              <LabelList
                dataKey="value"
                position="top"
                formatter={(v: unknown) => formatTRY((Number(v) || 0) * 100)}
                style={{ fontSize: 11 }}
              />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </article>
  );
}
