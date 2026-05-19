"use client";

import { useEffect } from "react";
import { X, Star, Sparkles, Leaf, Hand } from "lucide-react";
import type { ProductRead } from "@/lib/api/client";
import { cn, formatTRY } from "@/lib/utils";
import { ReviewAiSummaryCard } from "@/components/features/products/review-ai-summary-card";

interface Props {
  product: ProductRead | null;
  onClose: () => void;
}

// Faz 2: Bilinen attribute key'lerinin Türkçe label haritası.
// Faz 3'te Category.schema_definition'a taşınacak (DB-driven).
const ATTRIBUTE_LABELS: Record<string, string> = {
  scent: "Koku",
  burn_time_hours: "Yanma Süresi (saat)",
  dimensions: "Boyutlar",
  diameter_cm: "Çap (cm)",
  height_cm: "Yükseklik (cm)",
  skin_type: "Cilt Tipi",
  box_contents: "Kutu İçeriği",
  diffuser_lifetime_months: "Ömür (ay)",
  ram_gb: "RAM (GB)",
  ssd_gb: "SSD (GB)",
  watt: "Güç (W)",
  color: "Renk",
};

export function ProductDetailDrawer({ product, onClose }: Props) {
  useEffect(() => {
    if (!product) return;
    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [product, onClose]);

  if (!product) return null;

  const margin =
    product.price_cents > 0
      ? ((product.price_cents - product.cost_cents) / product.price_cents) * 100
      : 0;
  const profitCents = product.price_cents - product.cost_cents;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="drawer-title"
      className="fixed inset-0 z-50 flex"
    >
      <button
        type="button"
        aria-label="Kapat"
        className="flex-1 bg-black/40 backdrop-blur-sm"
        onClick={onClose}
      />
      <aside className="flex w-full max-w-lg flex-col overflow-y-auto bg-card shadow-2xl">
        <header className="flex items-center justify-between border-b border-border px-6 py-4">
          <div className="flex flex-col">
            <span className="text-xs uppercase tracking-wide text-muted-foreground">
              {product.category} · {product.code}
            </span>
            <h2 id="drawer-title" className="text-xl font-semibold tracking-tight">
              {product.name}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className={cn(
              "rounded-md p-2 text-muted-foreground hover:bg-muted hover:text-foreground",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            )}
            aria-label="Kapat"
          >
            <X className="h-4 w-4" />
          </button>
        </header>

        <div className="flex flex-1 flex-col gap-6 p-6">
          <section className="grid grid-cols-2 gap-3">
            <div className="rounded-lg border border-border bg-muted/30 p-3">
              <span className="text-xs text-muted-foreground">Satış fiyatı</span>
              <p className="text-lg font-semibold">{formatTRY(product.price_cents)}</p>
            </div>
            <div className="rounded-lg border border-border bg-muted/30 p-3">
              <span className="text-xs text-muted-foreground">Maliyet</span>
              <p className="text-lg font-semibold">{formatTRY(product.cost_cents)}</p>
            </div>
            <div className="rounded-lg border border-border bg-muted/30 p-3">
              <span className="text-xs text-muted-foreground">Birim kâr</span>
              <p className="text-lg font-semibold text-emerald-700 dark:text-emerald-400">
                {formatTRY(profitCents)}
              </p>
            </div>
            <div className="rounded-lg border border-border bg-muted/30 p-3">
              <span className="text-xs text-muted-foreground">Kâr marjı</span>
              <p className="text-lg font-semibold">%{margin.toFixed(1)}</p>
            </div>
          </section>

          <section className="space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Stok & Performans
            </h3>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
              <dt className="text-muted-foreground">Stok</dt>
              <dd className="font-medium">{product.stock_quantity} adet</dd>
              <dt className="text-muted-foreground">Puan</dt>
              <dd className="inline-flex items-center gap-1 font-medium">
                {product.rating_avg !== null ? (
                  <>
                    <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                    {product.rating_avg.toFixed(1)} ({product.rating_count})
                  </>
                ) : (
                  "—"
                )}
              </dd>
              <dt className="text-muted-foreground">Ağırlık</dt>
              <dd className="font-medium">
                {product.weight_grams ? `${product.weight_grams} g` : "—"}
              </dd>
            </dl>
          </section>

          {/* Faz 2: Kategori-spesifik özellikler dinamik render */}
          {Object.keys(product.attributes ?? {}).length > 0 && (
            <section className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Özellikler
              </h3>
              <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
                {Object.entries(product.attributes).map(([key, value]) => {
                  if (value === null || value === undefined || value === "") {
                    return null;
                  }
                  const display =
                    typeof value === "object" && value !== null
                      ? Object.entries(value as Record<string, unknown>)
                          .map(([k, v]) => `${k}: ${v}`)
                          .join(", ")
                      : String(value);
                  return (
                    <div key={key} className="contents">
                      <dt className="text-muted-foreground">{ATTRIBUTE_LABELS[key] ?? key}</dt>
                      <dd className="font-medium">{display}</dd>
                    </div>
                  );
                })}
              </dl>
            </section>
          )}

          {product.materials.length > 0 && (
            <section className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Malzemeler
              </h3>
              <div className="flex flex-wrap gap-1.5">
                {product.materials.map((m) => (
                  <span
                    key={m}
                    className="rounded-full bg-muted px-2.5 py-1 text-xs"
                  >
                    {m}
                  </span>
                ))}
              </div>
            </section>
          )}

          <section className="flex flex-wrap gap-2">
            {product.is_bestseller && (
              <span className="inline-flex items-center gap-1 rounded-full bg-primary/10 px-2 py-1 text-xs font-medium text-primary">
                <Sparkles className="h-3 w-3" /> Çok satan
              </span>
            )}
            {product.is_vegan && (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-1 text-xs font-medium text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200">
                <Leaf className="h-3 w-3" /> Vegan
              </span>
            )}
            {product.is_handmade && (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-1 text-xs font-medium text-amber-900 dark:bg-amber-950 dark:text-amber-200">
                <Hand className="h-3 w-3" /> El yapımı
              </span>
            )}
            {!product.is_active && (
              <span className="inline-flex items-center gap-1 rounded-full bg-muted px-2 py-1 text-xs font-medium text-muted-foreground">
                Pasif
              </span>
            )}
          </section>

          <ReviewAiSummaryCard productId={product.id} />

          {product.long_description && (
            <section className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Açıklama
              </h3>
              <p className="text-sm leading-relaxed text-foreground/80">
                {product.long_description}
              </p>
            </section>
          )}
        </div>
      </aside>
    </div>
  );
}
