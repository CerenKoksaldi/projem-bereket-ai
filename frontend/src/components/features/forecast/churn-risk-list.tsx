"use client";

import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "@/lib/api/client";
import { formatTRY } from "@/lib/utils";
import { cn } from "@/lib/utils";

function RiskBadge({ score }: { score: number }) {
  let cls: string;
  if (score >= 80) {
    cls = "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200";
  } else if (score >= 60) {
    cls = "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200";
  } else {
    cls = "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300";
  }
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center rounded-full px-2 py-0.5 text-[11px] font-bold tabular-nums",
        cls,
      )}
      aria-label={`Risk skoru: ${score}`}
    >
      {score}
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

function randomCouponCode() {
  return `KUPON-${Math.random().toString(36).slice(2, 7).toUpperCase()}`;
}

export function ChurnRiskList() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["forecast", "churn"],
    queryFn: api.forecast.churnRisk,
    staleTime: 30_000,
  });

  return (
    <article className="flex flex-col rounded-xl border border-border bg-card">
      <header className="border-b border-border px-5 py-4">
        <h3 className="text-sm font-semibold">Müşteri Kaybı Riski</h3>
        <p className="mt-0.5 text-xs text-muted-foreground">
          Satın alma alışkanlığı bozulan müşteriler.
        </p>
        {data && (
          <p className="mt-2 text-[11px] font-medium text-red-700 dark:text-red-400">
            Yüksek risk: {data.high_risk_count} müşteri
          </p>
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
          Şu an müşteri kaybı riski yok.
        </p>
      )}

      {data && data.items.length > 0 && (
        <ul className="divide-y divide-border">
          {data.items.slice(0, 10).map((item) => (
            <li
              key={item.customer_id}
              className="group flex items-center gap-3 px-5 py-3 transition hover:bg-muted/30"
            >
              <RiskBadge score={item.risk_score} />

              <div className="min-w-0 flex-1">
                <p
                  className="truncate text-sm font-medium"
                  title={item.customer_email}
                >
                  {item.customer_email}
                </p>
                <p className="mt-0.5 text-[11px] text-muted-foreground">
                  Son sipariş: {item.days_since_last} gün önce · Toplam:{" "}
                  {item.total_orders} sipariş · CLV:{" "}
                  {formatTRY(item.predicted_clv_cents)}
                </p>
              </div>

              <button
                type="button"
                onClick={() =>
                  toast.success(`Kupon gönderildi: ${randomCouponCode()}`)
                }
                className={cn(
                  "shrink-0 rounded-md border border-border bg-card px-2.5 py-1 text-[11px] font-medium",
                  "opacity-0 transition group-hover:opacity-100",
                  "hover:bg-muted focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                )}
                aria-label={`${item.customer_email} için kupon yolla`}
              >
                %10 Kupon Yolla
              </button>
            </li>
          ))}
        </ul>
      )}
    </article>
  );
}
