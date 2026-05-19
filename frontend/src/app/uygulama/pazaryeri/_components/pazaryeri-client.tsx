"use client";

import { MarketplaceOverviewCards } from "@/components/features/marketplace/marketplace-overview-cards";
import { MarketplaceComparisonTable } from "@/components/features/marketplace/marketplace-comparison-table";

export function PazaryeriClient() {
  return (
    <div className="space-y-6">
      <header className="flex flex-col gap-1">
        <h1 className="text-3xl font-semibold tracking-tight">
          Pazaryeri Optimizasyonu
        </h1>
        <p className="text-sm text-muted-foreground">
          Trendyol, Hepsiburada ve N11&apos;i tek panelden yönet. AI ile en kârlı platformu seç.
        </p>
      </header>

      <MarketplaceOverviewCards />

      <section className="space-y-4">
        <h2 className="text-lg font-medium">Platform Karşılaştırması</h2>
        <MarketplaceComparisonTable />
      </section>
    </div>
  );
}
