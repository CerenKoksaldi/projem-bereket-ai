"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { KpiCard } from "@/components/features/dashboard/kpi-card";
import { formatTRY } from "@/lib/utils";
import type { FinancePeriod } from "./period-selector";
import { useActiveProfile } from "@/contexts/business-profile-context";

interface Props {
  period: FinancePeriod;
}

export function FinanceKpiCards({ period }: Props) {
  const { activeProfileId } = useActiveProfile();
  const { data, isLoading, isError } = useQuery({
    queryKey: ["finance", "overview", period, activeProfileId],
    queryFn: () => api.finance.overview(period),
    staleTime: 30_000,
  });

  if (isError) {
    return (
      <div
        role="alert"
        className="rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive"
      >
        Finans verileri yüklenemedi.
      </div>
    );
  }

  const margin = data ? data.profit_margin * 100 : 0;

  return (
    <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
      <KpiCard
        label="Net Ciro"
        value={data ? formatTRY(data.net_revenue_cents) : "—"}
        subValue={data ? `${data.order_count.toLocaleString("tr-TR")} sipariş` : undefined}
        isLoading={isLoading}
      />
      <KpiCard
        label="Brüt Kâr"
        value={data ? formatTRY(data.gross_profit_cents) : "—"}
        subValue={data ? `Maliyet: ${formatTRY(data.cogs_cents)}` : undefined}
        isLoading={isLoading}
      />
      <KpiCard
        label="Kâr Marjı"
        value={data ? `%${margin.toFixed(1)}` : "—"}
        trend={data ? (margin < 10 ? "down" : margin > 25 ? "up" : "neutral") : undefined}
        isLoading={isLoading}
      />
      <KpiCard
        label="Ortalama Sepet"
        value={data ? formatTRY(data.avg_basket_cents) : "—"}
        subValue={data ? `İade: %${data.return_rate.toFixed(1)}` : undefined}
        isLoading={isLoading}
      />
    </div>
  );
}
