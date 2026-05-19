"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "@/lib/api/client";
import { cn } from "@/lib/utils";

type SeverityFilter = "all" | "yüksek" | "orta" | "düşük";

function SeverityBadge({ severity }: { severity: string }) {
  const map: Record<string, string> = {
    yüksek: "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200",
    orta: "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200",
    düşük: "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300",
  };
  const cls = map[severity] ?? map["düşük"];
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide",
        cls,
      )}
    >
      {severity}
    </span>
  );
}

function SkeletonRows() {
  return (
    <div className="space-y-3 p-4">
      {Array.from({ length: 5 }).map((_, i) => (
        <div key={i} className="h-14 animate-pulse rounded-md bg-muted/60" />
      ))}
    </div>
  );
}

export function StockoutRiskList() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["forecast", "stockout"],
    queryFn: api.forecast.stockoutRisk,
    staleTime: 30_000,
  });

  const [search, setSearch] = useState("");
  const [severityFilter, setSeverityFilter] = useState<SeverityFilter>("all");

  const filtered = useMemo(() => {
    if (!data?.items) return [];
    const term = search.trim().toLowerCase();
    return data.items.filter((item) => {
      if (severityFilter !== "all" && item.severity !== severityFilter) return false;
      if (term && !item.name.toLowerCase().includes(term)) return false;
      return true;
    });
  }, [data?.items, search, severityFilter]);

  const inputClasses = cn(
    "rounded-md border border-border bg-card px-2.5 py-1.5 text-xs",
    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
  );

  return (
    <article className="flex flex-col rounded-xl border border-border bg-card">
      <header className="border-b border-border px-5 py-4">
        <h3 className="text-sm font-semibold">Stok Tükenme Riski</h3>
        <p className="mt-0.5 text-xs text-muted-foreground">
          Mevcut satış hızıyla tükenmeye en yakın 10 ürün.
        </p>
        {data && (
          <div className="mt-2 flex gap-3">
            <span className="text-[11px] font-medium text-red-700 dark:text-red-400">
              Yüksek: {data.high_count}
            </span>
            <span className="text-[11px] font-medium text-amber-700 dark:text-amber-400">
              Orta: {data.medium_count}
            </span>
          </div>
        )}
        {data && data.items.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <input
              type="search"
              placeholder="Ürün ara…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className={cn(inputClasses, "flex-1 min-w-[140px]")}
              aria-label="Stokout listesinde ara"
            />
            <select
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value as SeverityFilter)}
              className={inputClasses}
              aria-label="Aciliyete göre filtrele"
            >
              <option value="all">Tümü</option>
              <option value="yüksek">Kritik (yüksek)</option>
              <option value="orta">Yakında (orta)</option>
              <option value="düşük">Güvenli (düşük)</option>
            </select>
          </div>
        )}
      </header>

      {isLoading && <SkeletonRows />}

      {isError && (
        <p className="p-5 text-sm text-destructive">
          Veri yüklenirken hata oluştu.
        </p>
      )}

      {data && data.items.length === 0 && (
        <p className="p-5 text-sm text-muted-foreground">
          Şu an stok riski yok.
        </p>
      )}

      {data && data.items.length > 0 && filtered.length === 0 && (
        <p className="p-5 text-sm text-muted-foreground">
          Filtreyle eşleşen ürün bulunamadı.
        </p>
      )}

      {data && filtered.length > 0 && (
        <ul className="divide-y divide-border">
          {filtered.slice(0, 10).map((item) => {
            const isUrgent =
              item.days_until_stockout !== null && item.days_until_stockout < 7;
            return (
              <li
                key={item.product_id}
                className="group flex items-center gap-3 px-5 py-3 transition hover:bg-muted/30"
              >
                <SeverityBadge severity={item.severity} />

                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{item.name}</p>
                  <p className="text-xs text-muted-foreground">{item.category}</p>
                  <p className="mt-0.5 text-[11px] text-muted-foreground">
                    Stok: {item.current_stock} adet · Günlük satış:{" "}
                    {item.daily_velocity.toFixed(2)}
                  </p>
                </div>

                <div className="flex shrink-0 flex-col items-end gap-1.5">
                  <span
                    className={cn(
                      "text-sm font-bold tabular-nums",
                      isUrgent ? "text-red-600 dark:text-red-400" : "text-foreground",
                    )}
                  >
                    {item.days_until_stockout !== null
                      ? `${item.days_until_stockout} gün`
                      : "—"}
                  </span>
                  <button
                    type="button"
                    onClick={() => toast.info("Tedarikçiye yönlendirildi")}
                    className={cn(
                      "rounded-md border border-border bg-card px-2 py-0.5 text-[11px] font-medium",
                      "opacity-0 transition group-hover:opacity-100",
                      "hover:bg-muted focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                    )}
                    aria-label={`${item.name} için sipariş ver`}
                  >
                    Sipariş Ver
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </article>
  );
}
