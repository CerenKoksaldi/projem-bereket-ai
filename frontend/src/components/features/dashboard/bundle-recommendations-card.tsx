"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { PackageOpen } from "lucide-react";
import { api, type BundleRecommendation } from "@/lib/api/client";
import { cn, formatTRY } from "@/lib/utils";
import { BundleContentModal } from "./bundle-content-modal";

// ─── Skeleton ─────────────────────────────────────────────────────────────────

function BundleSkeleton() {
  return (
    <div className="animate-pulse rounded-xl border border-border bg-card p-4 flex flex-col gap-3">
      <div className="h-4 w-3/4 rounded bg-muted" />
      <div className="h-3 w-1/3 rounded bg-muted" />
      <div className="h-3 w-2/3 rounded bg-muted" />
      <div className="mt-1 h-7 w-28 rounded bg-muted" />
    </div>
  );
}

// ─── Mini Bundle Card ─────────────────────────────────────────────────────────

interface BundleMiniCardProps {
  bundle: BundleRecommendation;
  onSelect: (bundle: BundleRecommendation) => void;
}

function BundleMiniCard({ bundle, onSelect }: BundleMiniCardProps) {
  const productLabel = bundle.products.map((p) => p.name).join(" + ");
  const avgValue = formatTRY(bundle.avg_bundle_value_cents);
  const disc = bundle.suggested_discount_pct;

  const isBasket = bundle.source === "basket";
  const sourceBadgeClass = isBasket
    ? "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300"
    : "bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-300";
  const sourceLabel = isBasket ? "Sipariş Verisi" : "Benzer Ürün";

  return (
    <article
      className={cn(
        "flex flex-col gap-2.5 rounded-xl border border-border bg-card p-4",
        "transition-shadow hover:shadow-md",
      )}
    >
      {/* Product names */}
      <p
        className="text-sm font-medium leading-snug line-clamp-2"
        title={productLabel}
      >
        {productLabel}
      </p>

      {/* Source badge */}
      <div className="flex items-center gap-2">
        <span
          className={cn(
            "inline-flex items-center rounded-full px-2 py-0.5 text-xs font-semibold",
            sourceBadgeClass,
          )}
        >
          {sourceLabel}
        </span>
        <span className="text-xs text-muted-foreground">
          %{Math.round(bundle.confidence * 100)} güven
        </span>
      </div>

      {/* Bundle value + discount */}
      <p className="text-xs text-muted-foreground">
        Paket değeri:{" "}
        <span className="font-medium text-foreground">{avgValue}</span>
        {disc > 0 && (
          <>
            {" "}
            |{" "}
            <span className="font-medium text-amber-600 dark:text-amber-400">
              -%{disc}
            </span>
          </>
        )}
      </p>

      {/* CTA */}
      <button
        type="button"
        onClick={() => onSelect(bundle)}
        className={cn(
          "mt-auto inline-flex w-fit items-center gap-1.5 rounded-md border border-border bg-transparent",
          "px-2.5 py-1.5 text-xs font-medium text-foreground",
          "hover:bg-muted transition-colors",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        )}
      >
        <PackageOpen className="h-3.5 w-3.5" aria-hidden="true" />
        AI İçerik Uret
      </button>
    </article>
  );
}

// ─── Bundle Recommendations Card (root export) ────────────────────────────────

export function BundleRecommendationsCard() {
  const [selectedBundle, setSelectedBundle] =
    useState<BundleRecommendation | null>(null);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["dashboard", "bundle-recommendations"],
    queryFn: () => api.dashboard.bundleRecommendations(3),
    staleTime: 60_000,
  });

  return (
    <section aria-label="Akıllı Paket Önerileri">
      {/* Card wrapper */}
      <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
        {/* Header */}
        <header className="mb-4 flex items-start justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold leading-tight">
              Akıllı Paket Önerileri
            </h2>
            <p className="text-xs text-muted-foreground mt-0.5">
              Birlikte sık satın alinanlar
            </p>
          </div>

          {data && (
            <div className="flex shrink-0 gap-2 text-xs text-muted-foreground">
              <span>
                {data.basket_pairs_found} sipariş çifti
              </span>
            </div>
          )}
        </header>

        {/* Content */}
        {isLoading && (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <BundleSkeleton />
            <BundleSkeleton />
            <BundleSkeleton />
          </div>
        )}

        {isError && (
          <div
            role="alert"
            className="flex items-center justify-between rounded-xl border border-destructive/30 bg-destructive/5 p-4"
          >
            <p className="text-sm text-destructive">
              Paket önerileri yüklenemedi.
            </p>
            <button
              type="button"
              onClick={() => void refetch()}
              className={cn(
                "rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium",
                "hover:bg-muted transition-colors",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              )}
            >
              Tekrar dene
            </button>
          </div>
        )}

        {!isLoading && !isError && data && data.items.length === 0 && (
          <div className="flex items-center justify-center py-10 text-sm text-muted-foreground">
            Yeterli siparis verisi henuz yok.
          </div>
        )}

        {!isLoading && !isError && data && data.items.length > 0 && (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            {data.items.map((bundle, idx) => (
              <BundleMiniCard
                key={idx}
                bundle={bundle}
                onSelect={setSelectedBundle}
              />
            ))}
          </div>
        )}
      </div>

      {/* Modal — rendered outside the card so stacking context is clean */}
      {selectedBundle && (
        <BundleContentModal
          bundle={selectedBundle}
          open={!!selectedBundle}
          onClose={() => setSelectedBundle(null)}
        />
      )}
    </section>
  );
}
