"use client";

import { useQuery } from "@tanstack/react-query";
import { Radar } from "lucide-react";
import { api } from "@/lib/api/client";
import { usePageState } from "@/contexts/page-state-context";
import { ProductPicker } from "@/components/features/competitor/product-picker";
import { ComparisonChart } from "@/components/features/competitor/comparison-chart";
import { StrategyCard } from "@/components/features/competitor/strategy-card";

// ─── Skeleton ─────────────────────────────────────────────────────────────────

function ComparisonSkeleton() {
  return (
    <div aria-hidden="true" className="animate-pulse space-y-4">
      {/* chart placeholder */}
      <div className="rounded-xl border border-border bg-card p-5">
        <div className="mb-4 h-4 w-40 rounded-md bg-muted" />
        <div className="h-[220px] w-full rounded-lg bg-muted" />
      </div>
      {/* cards placeholder */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {[0, 1, 2].map((i) => (
          <div
            key={i}
            className="rounded-xl border border-border bg-card p-4 space-y-3"
          >
            <div className="h-3 w-24 rounded-md bg-muted" />
            <div className="h-4 w-full rounded-md bg-muted" />
            <div className="h-4 w-3/4 rounded-md bg-muted" />
            <div className="h-3 w-16 rounded-md bg-muted" />
          </div>
        ))}
      </div>
    </div>
  );
}

// ─── Empty state ──────────────────────────────────────────────────────────────

function EmptyState() {
  return (
    <section className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-border bg-card/50 p-12 text-center">
      <Radar className="h-10 w-10 text-muted-foreground" aria-hidden />
      <h2 className="text-lg font-medium">Radar beklemede</h2>
      <p className="max-w-md text-sm text-muted-foreground">
        Radar odaklanacak ürünü seçin
      </p>
    </section>
  );
}

// ─── Error state ──────────────────────────────────────────────────────────────

function ErrorState({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="rounded-xl border border-destructive/40 bg-destructive/5 p-6 text-center">
      <p className="mb-3 text-sm text-muted-foreground">
        Rakip verileri yüklenemedi.
      </p>
      <button
        type="button"
        onClick={onRetry}
        className="rounded-md border border-border bg-card px-4 py-2 text-sm font-medium transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        Tekrar Dene
      </button>
    </div>
  );
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function RakipRadariPage() {
  const { competitorSelectedId: selectedId, setCompetitorSelectedId: setSelectedId } = usePageState();

  const {
    data,
    isPending,
    isError,
    refetch,
  } = useQuery({
    queryKey: ["competitors", "matches", selectedId],
    queryFn: () => api.competitors.matches(selectedId!),
    enabled: selectedId !== null,
    staleTime: 2 * 60 * 1000,
  });

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">Rakip Radarı</h1>
        <p className="text-muted-foreground">
          Rakip ürün fiyatlarını izle, pozisyonunu AI yorumuyla değerlendir.
        </p>
      </header>

      <ProductPicker selectedId={selectedId} onSelect={setSelectedId} />

      {selectedId === null && <EmptyState />}

      {selectedId !== null && isPending && <ComparisonSkeleton />}

      {selectedId !== null && isError && (
        <ErrorState onRetry={() => void refetch()} />
      )}

      {selectedId !== null && data && (
        <div className="space-y-6">
          <ComparisonChart result={data} />
          <StrategyCard productId={selectedId} />
        </div>
      )}
    </div>
  );
}
