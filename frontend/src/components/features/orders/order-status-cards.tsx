"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { KpiCard } from "@/components/features/dashboard/kpi-card";
import { formatTRY } from "@/lib/utils";

function statusLabel(status: string): string {
  return status
    .split(" ")
    .map((w) => w.charAt(0).toLocaleUpperCase("tr-TR") + w.slice(1))
    .join(" ");
}

export function OrderStatusCards() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["orders", "summary"],
    queryFn: () => api.orders.summary(),
    staleTime: 30_000,
  });

  if (isError) {
    return (
      <div
        role="alert"
        className="rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive"
      >
        Sipariş özeti yüklenemedi.
      </div>
    );
  }

  const cards = data
    ? [
        {
          label: "Toplam Sipariş",
          value: data.total_orders.toLocaleString("tr-TR"),
          sub: formatTRY(data.total_revenue_cents),
        },
        ...data.counts_by_status.map((c) => ({
          label: statusLabel(c.status),
          value: c.count.toLocaleString("tr-TR"),
          sub: formatTRY(c.total_cents),
        })),
      ]
    : Array.from({ length: 5 }).map(() => ({ label: "", value: "—", sub: "" }));

  return (
    <section className="space-y-2">
      <p className="text-xs text-muted-foreground">
        Tüm zamanlar — sipariş durumu özetleri
      </p>
      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-5">
        {cards.map((c, i) => (
          <KpiCard
            key={`${c.label}-${i}`}
            label={c.label || "—"}
            value={c.value}
            subValue={c.sub}
            isLoading={isLoading}
          />
        ))}
      </div>
    </section>
  );
}
