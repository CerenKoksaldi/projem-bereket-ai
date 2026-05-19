"use client";

import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, type IdleProduct } from "@/lib/api/client";
import { formatTRY, cn } from "@/lib/utils";
import { InfoTooltip } from "@/components/ui/info-tooltip";
import { useActiveProfile } from "@/contexts/business-profile-context";

// ─── Progress bar ─────────────────────────────────────────────────────────────

function FreshnessBar({ ratio }: { ratio: number }) {
  const pct = Math.round(Math.min(Math.max(ratio, 0), 1) * 100);

  const trackClass =
    pct >= 70
      ? "bg-green-500 dark:bg-green-400"
      : pct >= 40
        ? "bg-amber-500 dark:bg-amber-400"
        : "bg-red-500 dark:bg-red-400";

  const labelClass =
    pct >= 70
      ? "text-green-700 dark:text-green-400"
      : pct >= 40
        ? "text-amber-700 dark:text-amber-400"
        : "text-red-700 dark:text-red-400";

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-muted-foreground">
          Stok Sağlığı
        </span>
        <span className={cn("text-sm font-bold tabular-nums", labelClass)}>
          %{pct}
        </span>
      </div>
      <div
        role="progressbar"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={`Stok sağlığı: %${pct}`}
        className="h-2.5 w-full overflow-hidden rounded-full bg-muted"
      >
        <div
          className={cn("h-full rounded-full transition-all duration-500", trackClass)}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

// ─── Stat pill ────────────────────────────────────────────────────────────────

function StatPill({
  label,
  value,
  tooltip,
}: {
  label: string;
  value: string;
  tooltip?: string;
}) {
  return (
    <div className="flex flex-col gap-0.5 rounded-lg border border-border bg-muted/40 px-3 py-2">
      <span className="inline-flex items-center gap-1 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
        {label}
        {tooltip && (
          <InfoTooltip ariaLabel={`${label} açıklaması`} content={tooltip} />
        )}
      </span>
      <span className="text-sm font-semibold tabular-nums text-foreground">
        {value}
      </span>
    </div>
  );
}

// ─── Product row ──────────────────────────────────────────────────────────────

function SlowMoverRow({ item }: { item: IdleProduct }) {
  const truncatedName =
    item.product_name.length > 34
      ? item.product_name.slice(0, 34) + "..."
      : item.product_name;

  const daysLabel =
    item.days_since_last_sale >= 9999
      ? "Hiç satılmadı"
      : `${item.days_since_last_sale} gün`;

  return (
    <div className="flex items-center gap-3 rounded-lg border border-border bg-card/60 px-3 py-2.5 transition hover:bg-card">
      {/* Product info */}
      <div className="min-w-0 flex-1">
        <p
          className="truncate text-sm font-medium leading-snug"
          title={item.product_name}
        >
          {truncatedName}
        </p>
        <p className="mt-0.5 text-xs text-muted-foreground">
          {formatTRY(item.locked_cents)} bekliyor &middot; {daysLabel}
        </p>
      </div>

      {/* Discount badge */}
      <span
        className="inline-flex shrink-0 items-center rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-800 dark:bg-amber-900/30 dark:text-amber-300"
        aria-label={`Önerilen indirim: %${item.suggested_discount_pct}`}
      >
        -%{item.suggested_discount_pct}
      </span>

      {/* Action button */}
      <button
        type="button"
        onClick={() =>
          toast.info(
            "Aşağıdaki Fiyat Önerileri bölümünden ilgili ürünü bulabilirsiniz.",
          )
        }
        className={cn(
          "shrink-0 rounded-md border border-border px-2 py-1 text-xs font-medium text-muted-foreground",
          "transition hover:border-foreground/30 hover:text-foreground",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1",
        )}
        aria-label={`${item.product_name} için indirim uygula`}
      >
        İndirim Uygula
      </button>
    </div>
  );
}

// ─── Skeleton ─────────────────────────────────────────────────────────────────

function CardSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="animate-pulse rounded-xl border border-border bg-card p-5"
    >
      <div className="mb-5 space-y-1.5">
        <div className="h-4 w-48 rounded bg-muted" />
        <div className="h-3 w-32 rounded bg-muted" />
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div className="space-y-2">
          <div className="h-8 w-36 rounded bg-muted" />
          <div className="h-3 w-28 rounded bg-muted" />
        </div>
        <div className="space-y-2">
          <div className="h-3 w-24 rounded bg-muted" />
          <div className="h-2.5 w-full rounded-full bg-muted" />
        </div>
      </div>
      <div className="mt-4 space-y-2">
        {Array.from({ length: 5 }).map((_, i) => (
          <div key={i} className="h-12 rounded-lg bg-muted/60" />
        ))}
      </div>
    </div>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────

export function IdleCapitalCard() {
  const { activeProfileId } = useActiveProfile();
  const { data, isLoading, isError } = useQuery({
    queryKey: ["finance", "idle-capital", activeProfileId],
    queryFn: () => api.finance.idleCapital(),
    staleTime: 5 * 60 * 1000,
  });

  if (isLoading) {
    return <CardSkeleton />;
  }

  if (isError) {
    return (
      <div
        role="alert"
        className="rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive"
      >
        Atıl sermaye verileri yüklenemedi. Lütfen sayfayı yenileyiniz.
      </div>
    );
  }

  if (!data) return null;

  const top5 = data.slow_movers.slice(0, 5);

  return (
    <article
      aria-label="Stoğa Bağlı Sermaye"
      className="rounded-xl border border-border bg-card p-5"
    >
      {/* Header */}
      <header className="mb-5">
        <h2 className="text-base font-semibold">Stoğa Bağlı Sermaye</h2>
        <p className="text-xs text-muted-foreground">İçeride uyuyan para</p>
      </header>

      {/* Top section — 2 columns */}
      <div className="grid grid-cols-2 gap-5">
        {/* Left: big locked amount */}
        <div className="flex flex-col gap-1">
          <p
            className="text-2xl font-bold tabular-nums tracking-tight text-foreground"
            aria-label={`Atıl stokta ${formatTRY(data.slow_movers_locked_cents)} bekliyor`}
          >
            {formatTRY(data.slow_movers_locked_cents)}
          </p>
          <span className="text-xs text-muted-foreground">
            atıl stokta bekliyor
          </span>
        </div>

        {/* Right: freshness progress */}
        <div className="flex flex-col justify-center">
          <FreshnessBar ratio={data.freshness_ratio} />
        </div>
      </div>

      {/* Stat pills row */}
      <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        <StatPill
          label="Toplam Envanter"
          value={formatTRY(data.total_inventory_value_cents)}
        />
        <StatPill
          label="Aktif Stok"
          value={formatTRY(data.active_inventory_cents)}
        />
        <StatPill
          label="Ağır Hareket SKU"
          value={`${data.slow_sku_count} adet`}
          tooltip="Son 60 günde hiç satılmayan veya çok yavaş satıldığı için depoda atıl duran ürün çeşitleri."
        />
        <StatPill
          label="Toplam SKU"
          value={`${data.total_sku_count} adet`}
          tooltip="İşletmenizin satışa sunduğu toplam benzersiz ürün çeşidi sayısı."
        />
      </div>

      {/* Divider */}
      <div
        aria-hidden="true"
        className="my-5 border-t border-border"
      />

      {/* Top 5 slow movers */}
      <section aria-label="En yüksek atıl stok ürünleri">
        <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          En Çok Sermaye Döndüren Ürünler (Top 5)
        </h3>

        {top5.length === 0 ? (
          <p className="rounded-lg border border-dashed border-border py-6 text-center text-sm text-muted-foreground">
            Atıl stok ürünü bulunamadı. Harika!
          </p>
        ) : (
          <div className="space-y-2">
            {top5.map((item) => (
              <SlowMoverRow key={item.product_id} item={item} />
            ))}
          </div>
        )}
      </section>
    </article>
  );
}
