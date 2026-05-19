"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type CampaignOccasion } from "@/lib/api/client";
import { useActiveProfile } from "@/contexts/business-profile-context";
import { StockCriticalBanner } from "@/components/features/stock/stock-critical-banner";
import { StockTable } from "@/components/features/stock/stock-table";
import { CampaignCalendar } from "@/components/features/stock/campaign-calendar";
import { CampaignModal } from "@/components/features/stock/campaign-modal";

// ─── Error state ──────────────────────────────────────────────────────────────

function ErrorState({ onRetry }: { onRetry: () => void }) {
  return (
    <div
      role="alert"
      className="rounded-xl border border-destructive/40 bg-destructive/5 p-6 text-center"
    >
      <p className="mb-3 text-sm text-muted-foreground">
        Stok verileri yüklenemedi. Lütfen tekrar deneyin.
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

export default function StokPage() {
  const { activeProfileId } = useActiveProfile();
  const [selectedCampaign, setSelectedCampaign] = useState<CampaignOccasion | null>(null);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["stock", "overview", activeProfileId],
    queryFn: () => api.stock.overview(),
    staleTime: 2 * 60 * 1000,
  });

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">Stok Asistanı</h1>
        <p className="text-muted-foreground">
          Kritik stok seviyelerini izle, yenileme önerilerini gör.
        </p>
      </header>

      {isError && !isLoading && (
        <ErrorState onRetry={() => void refetch()} />
      )}

      <StockCriticalBanner critical={data?.critical ?? []} isLoading={isLoading} />

      {data?.upcoming_campaigns && data.upcoming_campaigns.length > 0 && (
        <section aria-label="Yaklaşan kampanyalar">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-muted-foreground">
            Yaklaşan Kampanya Dönemleri
          </h2>
          <CampaignCalendar
            campaigns={data.upcoming_campaigns}
            isLoading={isLoading}
            onSelect={setSelectedCampaign}
          />
        </section>
      )}

      <section aria-label="Stok tablosu">
        <StockTable products={data?.all ?? []} isLoading={isLoading} />
      </section>

      <CampaignModal
        occasion={selectedCampaign}
        onClose={() => setSelectedCampaign(null)}
      />
    </div>
  );
}
