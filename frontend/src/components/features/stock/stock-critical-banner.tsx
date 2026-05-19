"use client";

import { AlertTriangle } from "lucide-react";
import type { ProductStockSummary } from "@/lib/api/client";

interface Props {
  critical: ProductStockSummary[];
  isLoading: boolean;
}

export function StockCriticalBanner({ critical, isLoading }: Props) {
  if (isLoading) {
    return (
      <div aria-hidden className="h-24 animate-pulse rounded-xl border border-border bg-card" />
    );
  }

  if (critical.length === 0) {
    return (
      <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950 dark:text-emerald-100">
        Tüm ürünlerde stok yeterli — kritik uyarı yok.
      </div>
    );
  }

  const top = critical.slice(0, 3);

  return (
    <div
      role="alert"
      className="rounded-xl border border-red-200 bg-red-50 p-4 dark:border-red-900 dark:bg-red-950"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-red-600 dark:text-red-300" />
        <div className="flex-1">
          <h2 className="text-sm font-semibold text-red-900 dark:text-red-100">
            {critical.length} ürün kritik seviyede
          </h2>
          <p className="mt-0.5 text-xs text-red-900/80 dark:text-red-100/80">
            En düşük tedarik süreli ilk {top.length} ürün:
          </p>
          <ul className="mt-2 space-y-1 text-sm">
            {top.map((p) => (
              <li
                key={p.id}
                className="flex items-center justify-between gap-2 rounded-md bg-white/50 px-3 py-1.5 dark:bg-red-900/30"
              >
                <span className="font-medium text-red-900 dark:text-red-100">{p.name}</span>
                <span className="text-xs text-red-900/80 dark:text-red-100/80">
                  Stok: {p.stock_quantity} · Tedarik:{" "}
                  {p.days_of_supply !== null ? `${p.days_of_supply} gün` : "—"}
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
