"use client";

import { useQuery } from "@tanstack/react-query";
import { api, type SafetyStockItem } from "@/lib/api/client";
import { cn } from "@/lib/utils";
import { InfoTooltip } from "@/components/ui/info-tooltip";

// ─── Status badge ─────────────────────────────────────────────────────────────

type Status = SafetyStockItem["status"];

const STATUS_CONFIG: Record<
  Status,
  { label: string; className: string }
> = {
  ACIL: {
    label: "ACIL",
    className:
      "bg-red-100 text-red-900 font-bold dark:bg-red-950 dark:text-red-200",
  },
  yakinda_siparis: {
    label: "Yakında Sipariş",
    className:
      "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200",
  },
  yeterli: {
    label: "Yeterli",
    className:
      "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200",
  },
};

function StatusBadge({ status }: { status: Status }) {
  const cfg = STATUS_CONFIG[status];
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center rounded-full px-2 py-0.5 text-[11px] uppercase tracking-wide",
        cfg.className,
      )}
    >
      {cfg.label}
    </span>
  );
}

// ─── Skeleton ─────────────────────────────────────────────────────────────────

function SkeletonRows() {
  return (
    <div className="space-y-3 p-4" aria-hidden>
      {Array.from({ length: 5 }).map((_, i) => (
        <div key={i} className="h-10 animate-pulse rounded-md bg-muted/60" />
      ))}
    </div>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────

export function SafetyStockTable() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["forecast", "safety-stock"],
    queryFn: () => api.forecast.safetyStock(),
    staleTime: 60_000,
  });

  return (
    <article className="flex flex-col rounded-xl border border-border bg-card">
      <header className="border-b border-border px-5 py-4">
        <h3 className="inline-flex items-center gap-1 text-sm font-semibold">
          Emniyet Stoku Analizi
          <InfoTooltip
            ariaLabel="Emniyet Stoku açıklaması"
            content="Beklenmedik talep artışlarına veya tedarik gecikmelerine karşı depoda her zaman bulunması gereken minimum güvenlik stoku."
          />
        </h3>
        <p className="mt-0.5 text-xs text-muted-foreground">
          Yeniden sipariş noktası ve emniyet stoku seviyeleri.
          {data && (
            <span className="ml-2 tabular-nums">
              Tedarik süresi: {data.lead_time_days} gün · Hizmet seviyesi:{" "}
              {(data.service_level * 100).toFixed(0)}%
            </span>
          )}
        </p>
      </header>

      {isLoading && <SkeletonRows />}

      {isError && (
        <p role="alert" className="p-5 text-sm text-destructive">
          Emniyet stoku verileri yüklenirken hata oluştu.
        </p>
      )}

      {data && data.items.length === 0 && (
        <p className="p-5 text-sm text-muted-foreground">
          Tüm ürünler yeterli stok seviyesinde.
        </p>
      )}

      {data && data.items.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm" aria-label="Emniyet stoku tablosu">
            <thead className="border-b border-border bg-muted/30 text-[11px] uppercase tracking-wide text-muted-foreground">
              <tr>
                <th scope="col" className="w-8 px-4 py-3 text-right">#</th>
                <th scope="col" className="px-4 py-3 text-left">
                  Ürün Adı
                </th>
                <th scope="col" className="px-4 py-3 text-right">
                  Mevcut Stok
                </th>
                <th scope="col" className="px-4 py-3 text-right">
                  Günlük Talep
                </th>
                <th scope="col" className="px-4 py-3 text-right">
                  Emniyet Stoku
                </th>
                <th scope="col" className="px-4 py-3 text-right">
                  Yeniden Sipariş Noktası
                </th>
                <th scope="col" className="px-4 py-3 text-left">
                  Durum
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {data.items.slice(0, 10).map((item, index) => {
                const isUrgent = item.status === "ACIL";
                return (
                  <tr
                    key={item.product_id}
                    className={cn(
                      "border-l-4 transition hover:bg-muted/30",
                      isUrgent
                        ? "border-l-red-500 bg-red-50/30 dark:bg-red-950/20"
                        : "border-l-transparent",
                    )}
                  >
                    <td className="px-4 py-3 text-right text-xs tabular-nums text-muted-foreground">{index + 1}</td>
                    <td className="px-4 py-3 font-medium">
                      <span className="line-clamp-1">{item.product_name}</span>
                    </td>
                    <td
                      className={cn(
                        "px-4 py-3 text-right tabular-nums",
                        isUrgent && "font-semibold text-red-700 dark:text-red-400",
                      )}
                    >
                      {item.current_stock}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums">
                      {item.avg_daily_demand.toFixed(1)}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums">
                      {Math.round(item.safety_stock_units)}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums">
                      {Math.round(item.reorder_point)}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={item.status} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </article>
  );
}
