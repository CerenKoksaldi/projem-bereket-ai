"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { formatTRY } from "@/lib/utils";
import { cn } from "@/lib/utils";

function OverviewCardSkeleton() {
  return (
    <article
      aria-hidden="true"
      className="animate-pulse rounded-xl border border-border bg-card p-5 flex flex-col gap-3 min-h-[180px]"
    >
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="h-3 w-3 rounded-full bg-muted" />
          <div className="h-4 w-24 rounded-md bg-muted" />
        </div>
        <div className="h-5 w-12 rounded-full bg-muted" />
      </div>
      <div className="h-8 w-32 rounded-md bg-muted" />
      <div className="space-y-2">
        <div className="h-3 w-20 rounded-md bg-muted" />
        <div className="h-3 w-16 rounded-md bg-muted" />
      </div>
    </article>
  );
}

export function MarketplaceOverviewCards() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["marketplaces", "overview"],
    queryFn: () => api.marketplaces.overview(),
    staleTime: 15_000,
  });

  const { data: accountsData } = useQuery({
    queryKey: ["marketplaces", "list"],
    queryFn: () => api.marketplaces.list(),
    staleTime: 15_000,
  });

  if (isLoading) {
    return (
      <div className="grid gap-4 sm:grid-cols-3">
        <OverviewCardSkeleton />
        <OverviewCardSkeleton />
        <OverviewCardSkeleton />
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="rounded-xl border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive">
        Platform verileri yüklenemedi. Lütfen sayfayı yenileyin.
      </div>
    );
  }

  const accountsByCode = Object.fromEntries(
    (accountsData?.items ?? []).map((a) => [a.code, a]),
  );

  return (
    <div className="grid gap-4 sm:grid-cols-3">
      {data.platforms.map((platform) => {
        const account = accountsByCode[platform.code];
        const isConnected = account?.is_connected ?? true;
        const commissionPct = (platform.commission_rate * 100).toFixed(0);

        return (
          <article
            key={platform.marketplace_id}
            className="rounded-xl border border-border bg-card p-5 flex flex-col gap-4 transition-shadow hover:shadow-sm"
            style={{ borderTopColor: platform.color_hex, borderTopWidth: "3px" }}
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: platform.color_hex }}
                  aria-hidden
                />
                <span className="text-sm font-semibold">{platform.name}</span>
              </div>
              <span
                className={cn(
                  "inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium",
                  isConnected
                    ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200"
                    : "bg-muted text-muted-foreground",
                )}
              >
                {isConnected ? "Bağlı" : "Bağlı Değil"}
              </span>
            </div>

            <div>
              <p className="text-xs text-muted-foreground mb-0.5">Toplam Ciro (30g)</p>
              <p className="text-2xl font-bold tracking-tight">
                {formatTRY(platform.total_revenue_cents)}
              </p>
            </div>

            <div className="space-y-1.5 text-sm">
              <div className="flex items-center justify-between">
                <span className="text-muted-foreground text-xs">Komisyon</span>
                <span className="font-medium">%{commissionPct}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted-foreground text-xs">Aktif Liste</span>
                <span className="font-medium">
                  {platform.active_count} / {platform.listing_count}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted-foreground text-xs">Ort. Fiyat</span>
                <span className="font-medium">{formatTRY(platform.avg_price_cents)}</span>
              </div>
            </div>
          </article>
        );
      })}
    </div>
  );
}
