"use client";

import { useQuery } from "@tanstack/react-query";
import { api, type ProductFinanceBreakdownItem } from "@/lib/api/client";
import { formatTRY, cn } from "@/lib/utils";
import { InfoTooltip } from "@/components/ui/info-tooltip";
import type { FinancePeriod } from "./period-selector";
import { useActiveProfile } from "@/contexts/business-profile-context";

// ─── Types ────────────────────────────────────────────────────────────────────

interface Props {
  period: FinancePeriod;
}

// ─── Status badge config ──────────────────────────────────────────────────────

type StatusKey = ProductFinanceBreakdownItem["status"];

const STATUS_CONFIG: Record<
  StatusKey,
  { label: string; classes: string; description: string }
> = {
  yildiz: {
    label: "Yıldız",
    classes:
      "bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-300",
    description: "Hem kâr marjı yüksek hem de çok satan, işletmenin lokomotif ürünü.",
  },
  saglikli: {
    label: "Sağlıklı",
    classes:
      "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300",
    description: "Stok seviyesi ve satış hızına göre dengeli, sürdürülebilir ürün.",
  },
  marji_dusuk: {
    label: "Marjı Düşük",
    classes:
      "bg-orange-100 text-orange-800 dark:bg-orange-900/30 dark:text-orange-300",
    description: "Satıyor ancak kâr marjı zayıf — fiyat veya maliyet gözden geçirilmeli.",
  },
  zararina: {
    label: "Zararına",
    classes: "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300",
    description: "Her satışta zarar ettiren ürün — fiyat/maliyet acil revize edilmeli.",
  },
};

// ─── Skeleton loading ─────────────────────────────────────────────────────────

function SkeletonRows() {
  return (
    <div className="space-y-2" aria-hidden="true">
      {Array.from({ length: 5 }).map((_, i) => (
        <div
          key={i}
          className="h-14 animate-pulse rounded-lg bg-muted/60"
        />
      ))}
    </div>
  );
}

// ─── Single product row ───────────────────────────────────────────────────────

function ProductRow({ item }: { item: ProductFinanceBreakdownItem }) {
  const cfg = STATUS_CONFIG[item.status];
  const isNegative = item.status === "zararina";
  const isHealthy = item.status === "saglikli" || item.status === "yildiz";

  const truncatedName =
    item.product_name.length > 30
      ? item.product_name.slice(0, 30) + "..."
      : item.product_name;

  return (
    <div className="flex flex-col gap-1 rounded-lg border border-border bg-card/60 px-3 py-2.5 transition hover:bg-card">
      {/* Row 1: name + badge */}
      <div className="flex items-start justify-between gap-2">
        <span
          className="text-sm font-medium leading-snug"
          title={item.product_name}
        >
          {truncatedName}
        </span>
        <span
          title={cfg.description}
          className={cn(
            "inline-flex shrink-0 items-center rounded-full px-2 py-0.5 text-xs font-medium",
            cfg.classes,
          )}
        >
          {cfg.label}
        </span>
      </div>

      {/* Row 2: margin + net profit + commission */}
      <div className="flex items-center gap-3 text-xs">
        <span
          className={cn(
            "font-semibold",
            isNegative
              ? "text-red-600 dark:text-red-400"
              : isHealthy
                ? "text-green-700 dark:text-green-400"
                : "text-orange-600 dark:text-orange-400",
          )}
        >
          %{item.profit_margin_pct.toFixed(1)}
        </span>
        <span className="text-foreground">
          Net: {formatTRY(item.net_profit_cents)}
        </span>
        <span className="text-muted-foreground">
          Kom: {formatTRY(item.marketplace_commission_cents)}
        </span>
      </div>
    </div>
  );
}

// ─── Column ───────────────────────────────────────────────────────────────────

interface ColumnProps {
  title: string;
  description: string;
  items: ProductFinanceBreakdownItem[];
  isLoading: boolean;
  accentClass: string;
  titleTooltip?: string;
}

function ProductColumn({
  title,
  description,
  items,
  isLoading,
  accentClass,
  titleTooltip,
}: ColumnProps) {
  return (
    <section aria-label={title} className="flex flex-col gap-3">
      <div className="flex items-center gap-2">
        <div className={cn("h-3 w-1 rounded-full", accentClass)} />
        <div>
          <h3 className="inline-flex items-center gap-1 text-sm font-semibold">
            {title}
            {titleTooltip && (
              <InfoTooltip
                ariaLabel={`${title} açıklaması`}
                content={titleTooltip}
              />
            )}
          </h3>
          <p className="text-xs text-muted-foreground">{description}</p>
        </div>
      </div>

      {isLoading ? (
        <SkeletonRows />
      ) : items.length === 0 ? (
        <p className="rounded-lg border border-dashed border-border py-6 text-center text-sm text-muted-foreground">
          Bu dönemde satış verisi yok.
        </p>
      ) : (
        <div className="space-y-2">
          {items.slice(0, 10).map((item) => (
            <ProductRow key={item.product_id} item={item} />
          ))}
        </div>
      )}
    </section>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────

export function ProductFinanceBreakdownTable({ period }: Props) {
  const { activeProfileId } = useActiveProfile();
  const { data, isLoading, isError } = useQuery({
    queryKey: ["finance", "product-breakdown", period, activeProfileId],
    queryFn: () => api.finance.productBreakdown(period),
    staleTime: 60_000,
  });

  if (isError) {
    return (
      <div
        role="alert"
        className="rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive"
      >
        Ürün bazlı finansal veriler yüklenemedi.
      </div>
    );
  }

  return (
    <article className="rounded-xl border border-border bg-card p-5">
      {/* Header */}
      <header className="mb-5 flex flex-col gap-0.5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-base font-semibold">Ürün Bazlı Kâr Analizi</h2>
          <p className="text-xs text-muted-foreground">
            {isLoading
              ? "Yükleniyor…"
              : data
                ? `${data.total_products_sold} ürünün finansal özeti · ${data.period_label}`
                : "Veri yok"}
          </p>
        </div>
      </header>

      {/* Two-column grid */}
      <div className="grid gap-6 md:grid-cols-2">
        <ProductColumn
          title="Yüksek Kâr Marjı"
          titleTooltip="Kâr marjı en yüksek olan ve satıldığında işletmeye en çok nakit bırakan ürünler."
          description="Net kârlılığı en yüksek ilk 10 ürün"
          items={data?.top_earners ?? []}
          isLoading={isLoading}
          accentClass="bg-amber-400"
        />
        <ProductColumn
          title="Dikkat Gereken Ürünler"
          description="Kâr marjı en düşük veya zararda olan ürünler"
          items={data?.loss_leaders ?? []}
          isLoading={isLoading}
          accentClass="bg-red-400"
        />
      </div>
    </article>
  );
}
