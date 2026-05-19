"use client";

import { Star, AlertTriangle, CheckCircle2, Sparkles } from "lucide-react";
import type { ProductRead } from "@/lib/api/client";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn, formatTRY } from "@/lib/utils";

interface Props {
  products: ProductRead[];
  isLoading: boolean;
  onSelect: (product: ProductRead) => void;
}

function stockBadgeStyle(stock: number) {
  if (stock < 10)
    return {
      cls: "bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-200",
      Icon: AlertTriangle,
      label: "Düşük stok",
    };
  if (stock < 30)
    return {
      cls: "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200",
      Icon: AlertTriangle,
      label: "Orta stok",
    };
  return {
    cls: "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200",
    Icon: CheckCircle2,
    label: "Stokta",
  };
}

function profitMargin(price: number, cost: number): number {
  if (price <= 0) return 0;
  return ((price - cost) / price) * 100;
}

function GridSkeleton() {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {Array.from({ length: 8 }).map((_, i) => (
        <div
          key={i}
          aria-hidden="true"
          className="h-44 animate-pulse rounded-xl border border-border bg-card"
        />
      ))}
    </div>
  );
}

export function ProductGrid({ products, isLoading, onSelect }: Props) {
  if (isLoading) return <GridSkeleton />;

  if (products.length === 0) {
    return (
      <div className="rounded-xl border border-border bg-card p-12 text-center text-sm text-muted-foreground">
        Bu filtreyle ürün bulunamadı.
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {products.map((p) => {
        const stock = stockBadgeStyle(p.stock_quantity);
        const margin = profitMargin(p.price_cents, p.cost_cents);
        return (
          <button
            key={p.id}
            type="button"
            onClick={() => onSelect(p)}
            className={cn(
              "flex flex-col gap-3 rounded-xl border border-border bg-card p-4 text-left",
              "hover:border-primary hover:shadow-md transition",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            )}
          >
            <div className="flex items-start justify-between gap-2">
              <div className="flex flex-col gap-1">
                <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                  {p.category}
                </span>
                <h3 className="text-sm font-semibold leading-tight">{p.name}</h3>
                {typeof p.attributes?.scent === "string" && (
                  <span className="text-xs text-muted-foreground">
                    {String(p.attributes.scent)}
                  </span>
                )}
              </div>
              {p.is_bestseller && (
                <Tooltip>
                  <TooltipTrigger asChild>
                    <span
                      className="flex shrink-0 cursor-help items-center gap-0.5 rounded-full bg-primary/10 px-1.5 py-0.5 text-[10px] font-semibold text-primary"
                      aria-label="Çok satan"
                      tabIndex={0}
                    >
                      <Sparkles className="h-3 w-3" />
                    </span>
                  </TooltipTrigger>
                  <TooltipContent className="max-w-xs text-xs leading-snug">
                    Yüksek kâr marjı ve hızlı satış hızına sahip çok satan ürünler.
                  </TooltipContent>
                </Tooltip>
              )}
            </div>

            <div className="flex items-baseline gap-2">
              <span className="text-lg font-bold">{formatTRY(p.price_cents)}</span>
              <span className="text-xs text-muted-foreground">
                marj %{margin.toFixed(0)}
              </span>
            </div>

            <div className="flex items-center justify-between">
              <span
                className={cn(
                  "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium",
                  stock.cls,
                )}
              >
                <stock.Icon className="h-3 w-3" />
                {p.stock_quantity} adet
              </span>
              {p.rating_avg !== null && p.rating_count > 0 && (
                <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                  <Star className="h-3 w-3 fill-amber-400 text-amber-400" />
                  {p.rating_avg.toFixed(1)} · {p.rating_count}
                </span>
              )}
            </div>
          </button>
        );
      })}
    </div>
  );
}
