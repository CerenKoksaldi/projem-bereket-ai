"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { TrendingUp, TrendingDown, Sparkles } from "lucide-react";
import { api, type PricingRecommendation } from "@/lib/api/client";
import { PricingActionModal } from "./pricing-action-modal";
import { formatTRY, cn } from "@/lib/utils";
import { useActiveProfile } from "@/contexts/business-profile-context";

// ─── Helpers ──────────────────────────────────────────────────────────────────

function truncate(str: string, max: number): string {
  return str.length > max ? str.slice(0, max) + "..." : str;
}

// ─── Confidence bar ───────────────────────────────────────────────────────────

function ConfidenceBar({
  confidence,
  accent,
}: {
  confidence: number;
  accent: "green" | "amber";
}) {
  const pct = Math.round(Math.min(Math.max(confidence, 0), 1) * 100);
  const fillClass =
    accent === "green"
      ? "bg-green-500 dark:bg-green-400"
      : "bg-amber-500 dark:bg-amber-400";

  return (
    <div
      role="progressbar"
      aria-valuenow={pct}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={`Güven seviyesi: %${pct}`}
      className="h-1 w-full overflow-hidden rounded-full bg-muted"
    >
      <div
        className={cn("h-full rounded-full transition-all duration-500", fillClass)}
        style={{ width: `${pct}%` }}
      />
    </div>
  );
}

// ─── Recommendation row ───────────────────────────────────────────────────────

interface RowProps {
  rec: PricingRecommendation;
  accent: "green" | "amber";
  onAnalyze: (rec: PricingRecommendation) => void;
}

function RecommendationRow({ rec, accent, onAnalyze }: RowProps) {
  const isIncrease = accent === "green";

  const changePctDisplay = isIncrease
    ? `+%${rec.change_pct.toFixed(1)}`
    : `-%${Math.abs(rec.change_pct).toFixed(1)}`;

  const badgeClass = isIncrease
    ? "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300"
    : "bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-300";

  const deltaClass = isIncrease
    ? "text-green-700 dark:text-green-400"
    : "text-amber-700 dark:text-amber-400";

  const deltaSign = rec.expected_monthly_revenue_delta_cents >= 0 ? "+" : "";

  return (
    <div className="flex items-center gap-3 rounded-lg border border-border bg-card/60 px-3 py-2.5 transition hover:bg-card">
      {/* Product name + confidence bar */}
      <div className="min-w-0 flex-1">
        <p
          className="truncate text-sm font-medium leading-snug"
          title={rec.product_name}
        >
          {truncate(rec.product_name, 28)}
        </p>
        <div className="mt-1 flex items-center gap-2">
          <span className="whitespace-nowrap text-xs text-muted-foreground tabular-nums">
            {formatTRY(rec.current_price_cents)} &rarr;{" "}
            {formatTRY(rec.suggested_price_cents)}
          </span>
        </div>
        <div className="mt-1.5">
          <ConfidenceBar confidence={rec.confidence} accent={accent} />
        </div>
      </div>

      {/* change_pct badge */}
      <span
        className={cn(
          "inline-flex shrink-0 items-center rounded-full px-2 py-0.5 text-xs font-semibold",
          badgeClass,
        )}
        aria-label={`Fiyat değişimi: ${changePctDisplay}`}
      >
        {changePctDisplay}
      </span>

      {/* Monthly delta */}
      <span
        className={cn(
          "hidden shrink-0 text-xs font-semibold tabular-nums sm:inline",
          deltaClass,
        )}
        aria-label={`Beklenen aylık delta: ${deltaSign}${formatTRY(rec.expected_monthly_revenue_delta_cents)}`}
      >
        {deltaSign}
        {formatTRY(rec.expected_monthly_revenue_delta_cents)}
      </span>

      {/* AI analysis button */}
      <button
        type="button"
        onClick={() => onAnalyze(rec)}
        className={cn(
          "shrink-0 inline-flex items-center gap-1 rounded-md border border-border px-2 py-1 text-xs font-medium text-muted-foreground",
          "transition hover:border-foreground/30 hover:text-foreground",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1",
        )}
        aria-label={`${rec.product_name} için AI analizi`}
      >
        <Sparkles className="h-3 w-3" />
        AI Analizi
      </button>
    </div>
  );
}

// ─── Column skeleton ──────────────────────────────────────────────────────────

function ColumnSkeleton() {
  return (
    <div aria-hidden="true" className="space-y-2">
      {Array.from({ length: 5 }).map((_, i) => (
        <div
          key={i}
          className="h-[72px] animate-pulse rounded-lg bg-muted/60"
        />
      ))}
    </div>
  );
}

// ─── Main card ────────────────────────────────────────────────────────────────

export function PricingRecommendationsCard() {
  const { activeProfileId } = useActiveProfile();
  const [selectedRec, setSelectedRec] = useState<PricingRecommendation | null>(null);

  const { data, isLoading, isError } = useQuery({
    queryKey: ["finance", "pricing-recommendations", activeProfileId],
    queryFn: () => api.finance.pricingRecommendations(),
    staleTime: 5 * 60 * 1000,
  });

  // ── Loading state ──
  if (isLoading) {
    return (
      <article
        aria-label="Dinamik Fiyatlandırma Önerileri yükleniyor"
        className="rounded-xl border border-border bg-card p-5"
      >
        <div className="mb-5 animate-pulse space-y-1.5">
          <div className="h-4 w-56 rounded bg-muted" />
          <div className="h-3 w-40 rounded bg-muted" />
        </div>
        {/* Summary bar skeleton */}
        <div className="mb-5 flex animate-pulse gap-4">
          <div className="h-8 w-40 rounded-lg bg-muted" />
          <div className="h-8 w-40 rounded-lg bg-muted" />
        </div>
        {/* 2-column skeleton */}
        <div className="grid gap-6 lg:grid-cols-2">
          <ColumnSkeleton />
          <ColumnSkeleton />
        </div>
      </article>
    );
  }

  // ── Error state ──
  if (isError) {
    return (
      <div
        role="alert"
        className="rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive"
      >
        Fiyatlandırma önerileri yüklenemedi. Lütfen sayfayı yenileyiniz.
      </div>
    );
  }

  // ── Empty state ──
  const hasData =
    data && (data.increases.length > 0 || data.decreases.length > 0);

  if (!hasData) {
    return (
      <article
        aria-label="Dinamik Fiyatlandırma Önerileri"
        className="rounded-xl border border-border bg-card p-5"
      >
        <header className="mb-4">
          <h2 className="text-base font-semibold">Dinamik Fiyatlandırma Önerileri</h2>
          <p className="text-xs text-muted-foreground">
            Satış hızı ve stok durumuna göre AI fiyat tavsiyeleri
          </p>
        </header>
        <p className="rounded-lg border border-dashed border-border py-8 text-center text-sm text-muted-foreground">
          Yeterli veri yok — daha fazla satış verisi gerekiyor.
        </p>
      </article>
    );
  }

  return (
    <>
      <article
        aria-label="Dinamik Fiyatlandırma Önerileri"
        className="rounded-xl border border-border bg-card p-5"
      >
        {/* Header */}
        <header className="mb-4">
          <h2 className="text-base font-semibold">Dinamik Fiyatlandırma Önerileri</h2>
          <p className="text-xs text-muted-foreground">
            Satış hızı ve stok durumuna göre AI fiyat tavsiyeleri
          </p>
        </header>

        {/* Summary bar */}
        <div className="mb-5 flex flex-wrap gap-3">
          {data.total_expected_gain_cents > 0 && (
            <div className="flex items-center gap-2 rounded-lg border border-green-200 bg-green-50 px-3 py-2 dark:border-green-800/40 dark:bg-green-900/20">
              <TrendingUp className="h-4 w-4 text-green-600 dark:text-green-400" />
              <div>
                <span className="text-[10px] font-medium uppercase tracking-wide text-green-700 dark:text-green-400">
                  Beklenen Kazanç
                </span>
                <p
                  className="text-sm font-bold tabular-nums text-green-800 dark:text-green-300"
                  aria-label={`Beklenen aylık kazanç: ${formatTRY(data.total_expected_gain_cents)}`}
                >
                  +{formatTRY(data.total_expected_gain_cents)}
                </p>
              </div>
            </div>
          )}
          {data.total_expected_savings_cents > 0 && (
            <div className="flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 dark:border-amber-800/40 dark:bg-amber-900/20">
              <TrendingDown className="h-4 w-4 text-amber-600 dark:text-amber-400" />
              <div>
                <span className="text-[10px] font-medium uppercase tracking-wide text-amber-700 dark:text-amber-400">
                  Tasarruf / Dönüşüm
                </span>
                <p
                  className="text-sm font-bold tabular-nums text-amber-800 dark:text-amber-300"
                  aria-label={`Beklenen aylık tasarruf: ${formatTRY(data.total_expected_savings_cents)}`}
                >
                  {formatTRY(data.total_expected_savings_cents)}
                </p>
              </div>
            </div>
          )}
        </div>

        {/* 2-column grid */}
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Left: Increases */}
          <section aria-label="Fiyat artır önerileri">
            <h3 className="mb-3 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-green-700 dark:text-green-400">
              <TrendingUp className="h-3.5 w-3.5" />
              Fiyat Artır ({data.increases.length})
            </h3>
            {data.increases.length === 0 ? (
              <p className="rounded-lg border border-dashed border-border py-4 text-center text-xs text-muted-foreground">
                Fiyat artış önerisi yok
              </p>
            ) : (
              <div className="space-y-2">
                {data.increases.map((rec) => (
                  <RecommendationRow
                    key={rec.product_id}
                    rec={rec}
                    accent="green"
                    onAnalyze={setSelectedRec}
                  />
                ))}
              </div>
            )}
          </section>

          {/* Right: Decreases */}
          <section aria-label="İndirim uygula önerileri">
            <h3 className="mb-3 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-amber-700 dark:text-amber-400">
              <TrendingDown className="h-3.5 w-3.5" />
              İndirim Uygula ({data.decreases.length})
            </h3>
            {data.decreases.length === 0 ? (
              <p className="rounded-lg border border-dashed border-border py-4 text-center text-xs text-muted-foreground">
                İndirim önerisi yok
              </p>
            ) : (
              <div className="space-y-2">
                {data.decreases.map((rec) => (
                  <RecommendationRow
                    key={rec.product_id}
                    rec={rec}
                    accent="amber"
                    onAnalyze={setSelectedRec}
                  />
                ))}
              </div>
            )}
          </section>
        </div>
      </article>

      {/* SSE modal — rendered outside the article, portal-like via fixed positioning */}
      {selectedRec && (
        <PricingActionModal
          recommendation={selectedRec}
          open={selectedRec !== null}
          onClose={() => setSelectedRec(null)}
        />
      )}
    </>
  );
}
