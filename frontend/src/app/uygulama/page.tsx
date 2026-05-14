import { Suspense } from "react";
import { DashboardClient } from "./_components/dashboard-client";
import { KpiGrid } from "./_components/kpi-grid";
import { ResetButton } from "./_components/reset-button";
import { HealthStatus } from "./_components/health-status";

export default function AnaPanelPage() {
  return (
    <div className="space-y-8">
      {/* Phase 4: real dashboard — period selector, KPI cards, gauge, chart, AI summary */}
      <DashboardClient />

      {/* Veri Sayımı — row counts from the original Phase 2 grid */}
      <section aria-label="Veri sayımı">
        <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-muted-foreground">
          Veri Sayımı
        </h2>
        <KpiGrid />
      </section>

      {/* Demo reset */}
      <section aria-label="Demo kontrolü">
        <ResetButton />
      </section>

      {/* System health */}
      <section
        aria-label="Sistem durumu"
        className="rounded-xl border border-border bg-card p-6"
      >
        <h2 className="mb-3 text-sm font-medium text-muted-foreground">
          Bağlantı kontrolü
        </h2>
        <Suspense
          fallback={
            <div className="text-sm text-muted-foreground">Yükleniyor…</div>
          }
        >
          <HealthStatus />
        </Suspense>
      </section>
    </div>
  );
}
