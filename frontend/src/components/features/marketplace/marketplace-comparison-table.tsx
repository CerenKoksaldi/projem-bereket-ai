"use client";

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "@/lib/api/client";
import type { MarketplaceListingRead } from "@/lib/api/client";
import { formatTRY } from "@/lib/utils";
import { cn } from "@/lib/utils";
import { MarketplaceEditableField } from "./marketplace-editable-field";
import { MarketplaceOptimizeModal } from "./marketplace-optimize-modal";

const STATUS_COLORS: Record<string, string> = {
  active:
    "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200",
  out_of_stock:
    "bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-200",
  paused:
    "bg-muted text-muted-foreground",
};

const STATUS_LABELS: Record<string, string> = {
  active: "Aktif",
  out_of_stock: "Stok Yok",
  paused: "Duraklatıldı",
};

function StatusPill({ status }: { status: string }) {
  const color =
    STATUS_COLORS[status] ?? "bg-muted text-muted-foreground";
  const label = STATUS_LABELS[status] ?? status;
  return (
    <span
      className={cn(
        "inline-flex rounded-full px-2 py-0.5 text-[11px] font-medium",
        color,
      )}
    >
      {label}
    </span>
  );
}

function ComparisonCardSkeleton() {
  return (
    <div className="animate-pulse rounded-xl border border-border bg-card p-5 flex flex-col gap-3 min-h-[280px]">
      <div className="h-4 w-28 rounded-md bg-muted" />
      <div className="h-3 w-20 rounded-md bg-muted" />
      <div className="space-y-2 mt-2">
        {Array.from({ length: 6 }).map((_, i) => (
          <div key={i} className="flex justify-between">
            <div className="h-3 w-20 rounded-md bg-muted" />
            <div className="h-3 w-16 rounded-md bg-muted" />
          </div>
        ))}
      </div>
    </div>
  );
}

interface ListingCardProps {
  listing: MarketplaceListingRead;
  isBest: boolean;
  isWorst: boolean;
  commissionRate: number;
  costCents: number;
  productId: number;
}

function ListingCard({
  listing,
  isBest,
  isWorst,
  commissionRate,
  costCents,
  productId,
}: ListingCardProps) {
  const queryClient = useQueryClient();

  const { mutate: updateListing, isPending } = useMutation({
    mutationFn: (payload: Parameters<typeof api.marketplaces.updateListing>[1]) =>
      api.marketplaces.updateListing(listing.id, payload),
    onSuccess: () => {
      toast.success("Güncellendi");
      void queryClient.invalidateQueries({
        queryKey: ["marketplaces", "listings", productId],
      });
    },
    onError: () => {
      toast.error("Güncelleme başarısız");
    },
  });

  const netProfitCents =
    listing.listing_price_cents -
    costCents -
    Math.round(listing.listing_price_cents * commissionRate);

  const netProfitPositive = netProfitCents >= 0;

  return (
    <article
      className={cn(
        "rounded-xl border border-border bg-card p-5 flex flex-col gap-4 transition-shadow",
        isBest && "ring-2 ring-emerald-400",
        isWorst && !isBest && "ring-2 ring-red-400",
      )}
      style={{
        borderTopColor: listing.marketplace_code === "trendyol"
          ? "#FF6000"
          : listing.marketplace_code === "hepsiburada"
          ? "#FF6000"
          : "#1D3461",
      }}
    >
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold">{listing.marketplace_name}</span>
          {isBest && (
            <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
              En Kârlı
            </span>
          )}
          {isWorst && !isBest && (
            <span className="rounded-full bg-red-100 px-2 py-0.5 text-[10px] font-semibold text-red-800 dark:bg-red-950 dark:text-red-200">
              En Zayıf
            </span>
          )}
        </div>
        <StatusPill status={listing.status} />
      </div>

      <div className="space-y-2.5 text-sm">
        <div className="flex items-center justify-between">
          <span className="text-muted-foreground text-xs">Liste No</span>
          <span className="font-mono text-xs">{listing.external_listing_id}</span>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-muted-foreground text-xs">Fiyat</span>
          <MarketplaceEditableField
            value={String(listing.listing_price_cents)}
            displayValue={formatTRY(listing.listing_price_cents)}
            ariaLabel={`${listing.marketplace_name} fiyat`}
            isPending={isPending}
            onConfirm={(raw) => {
              const cents = Math.round(Number(raw));
              if (!isNaN(cents) && cents > 0) {
                updateListing({ listing_price_cents: cents });
              }
            }}
          />
        </div>

        <div className="flex items-center justify-between">
          <span className="text-muted-foreground text-xs">Stok</span>
          <MarketplaceEditableField
            value={String(listing.listing_stock)}
            displayValue={`${listing.listing_stock} adet`}
            ariaLabel={`${listing.marketplace_name} stok`}
            isPending={isPending}
            onConfirm={(raw) => {
              const qty = Math.round(Number(raw));
              if (!isNaN(qty) && qty >= 0) {
                updateListing({ listing_stock: qty });
              }
            }}
          />
        </div>

        <div className="flex items-center justify-between">
          <span className="text-muted-foreground text-xs">Satış (30g)</span>
          <span className="font-medium">{listing.sale_count_30d}</span>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-muted-foreground text-xs">Görüntülenme (30g)</span>
          <span className="font-medium">{listing.view_count_30d}</span>
        </div>

        <div className="flex items-center justify-between border-t border-border pt-2">
          <span className="text-muted-foreground text-xs">Net Birim Kâr</span>
          <span
            className={cn(
              "font-semibold",
              netProfitPositive ? "text-emerald-600" : "text-destructive",
            )}
          >
            {formatTRY(netProfitCents)}
          </span>
        </div>
      </div>
    </article>
  );
}

function EmptyState() {
  return (
    <div className="rounded-xl border border-dashed border-border p-10 text-center text-sm text-muted-foreground">
      Bu ürün için herhangi bir pazaryeri listesi bulunamadı.
    </div>
  );
}

export function MarketplaceComparisonTable() {
  const [selectedProductId, setSelectedProductId] = useState<number | null>(null);
  const [optimizeOpen, setOptimizeOpen] = useState(false);

  const { data: productsData, isLoading: productsLoading } = useQuery({
    queryKey: ["products", "list"],
    queryFn: () => api.products.list(),
    staleTime: 15_000,
  });

  const { data: comparisonData, isLoading: comparisonLoading } = useQuery({
    queryKey: ["marketplaces", "listings", selectedProductId],
    queryFn: () => api.marketplaces.listings(selectedProductId!),
    enabled: selectedProductId !== null,
    staleTime: 15_000,
  });

  const { data: overviewData } = useQuery({
    queryKey: ["marketplaces", "overview"],
    queryFn: () => api.marketplaces.overview(),
    staleTime: 15_000,
  });

  const commissionByCode = Object.fromEntries(
    (overviewData?.platforms ?? []).map((p) => [p.code, p.commission_rate]),
  );

  const selectedProduct = productsData?.items.find(
    (p) => p.id === selectedProductId,
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-1.5">
        <label
          htmlFor="product-picker"
          className="text-sm font-medium"
        >
          Ürün Seçin
        </label>
        <select
          id="product-picker"
          aria-label="Karşılaştırılacak ürünü seçin"
          disabled={productsLoading}
          value={selectedProductId ?? ""}
          onChange={(e) =>
            setSelectedProductId(
              e.target.value ? Number(e.target.value) : null,
            )
          }
          className={cn(
            "w-full max-w-sm rounded-lg border border-border bg-background px-3 py-2 text-sm",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            "disabled:opacity-50 disabled:cursor-not-allowed",
          )}
        >
          <option value="">-- Ürün seçin --</option>
          {(productsData?.items ?? []).map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </div>

      {selectedProductId !== null && (
        <>
          {comparisonLoading ? (
            <div className="grid gap-4 md:grid-cols-3">
              <ComparisonCardSkeleton />
              <ComparisonCardSkeleton />
              <ComparisonCardSkeleton />
            </div>
          ) : !comparisonData ||
            comparisonData.listings_by_platform.length === 0 ? (
            <EmptyState />
          ) : (
            <>
              <div className="grid gap-4 md:grid-cols-3">
                {comparisonData.listings_by_platform.map((listing) => {
                  const commission =
                    commissionByCode[listing.marketplace_code] ?? 0;
                  return (
                    <ListingCard
                      key={listing.id}
                      listing={listing}
                      isBest={
                        listing.marketplace_code ===
                        comparisonData.best_platform_code
                      }
                      isWorst={
                        listing.marketplace_code ===
                        comparisonData.worst_platform_code
                      }
                      commissionRate={commission}
                      costCents={comparisonData.product.cost_cents}
                      productId={selectedProductId}
                    />
                  );
                })}
              </div>

              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => setOptimizeOpen(true)}
                  className={cn(
                    "inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground",
                    "hover:opacity-90 transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  )}
                >
                  AI ile Optimize Et
                </button>
              </div>
            </>
          )}

          <MarketplaceOptimizeModal
            open={optimizeOpen}
            productId={selectedProductId}
            productName={
              comparisonData?.product.name ??
              selectedProduct?.name ??
              "Ürün"
            }
            onClose={() => setOptimizeOpen(false)}
          />
        </>
      )}
    </div>
  );
}
