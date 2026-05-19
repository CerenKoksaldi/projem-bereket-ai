"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { cn, formatTRY } from "@/lib/utils";
import { api } from "@/lib/api/client";
import { useActiveProfile } from "@/contexts/business-profile-context";
import { usePageState } from "@/contexts/page-state-context";
import { KpiCard } from "@/components/features/dashboard/kpi-card";
import { BereketScoreGauge } from "@/components/features/dashboard/bereket-score-gauge";
import { SalesTrendChart } from "@/components/features/dashboard/sales-trend-chart";
import { AiSummaryCard } from "@/components/features/dashboard/ai-summary-card";
import { BundleRecommendationsCard } from "@/components/features/dashboard/bundle-recommendations-card";

// ─── Period selector ──────────────────────────────────────────────────────────

const PERIOD_OPTIONS = [
  { label: "Son 7 Gün", value: "7d" },
  { label: "Son 30 Gün", value: "30d" },
  { label: "Tüm Zamanlar", value: "all" },
] as const;

type Period = (typeof PERIOD_OPTIONS)[number]["value"];

interface PeriodSelectorProps {
  value: Period;
  onChange: (p: Period) => void;
}

function PeriodSelector({ value, onChange }: PeriodSelectorProps) {
  return (
    <div
      role="group"
      aria-label="Zaman periyodu seç"
      className="inline-flex rounded-lg border border-border bg-muted/40 p-0.5"
    >
      {PERIOD_OPTIONS.map((opt) => (
        <button
          key={opt.value}
          type="button"
          onClick={() => onChange(opt.value)}
          aria-pressed={value === opt.value}
          className={cn(
            "rounded-md px-3 py-1.5 text-xs font-medium transition-all",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1",
            value === opt.value
              ? "bg-card text-foreground shadow-sm"
              : "text-muted-foreground hover:text-foreground",
          )}
        >
          {opt.label}
        </button>
      ))}
    </div>
  );
}

// ─── KPI Row ──────────────────────────────────────────────────────────────────

interface KpiRowProps {
  period: Period;
}

function KpiRow({ period }: KpiRowProps) {
  const { activeProfileId } = useActiveProfile();
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["dashboard", "kpis", period, activeProfileId],
    queryFn: () => api.dashboard.kpis(period),
    staleTime: 30_000,
  });

  if (isError) {
    return (
      <div
        role="alert"
        className="col-span-4 rounded-xl border border-destructive/30 bg-destructive/5 p-5 flex items-center justify-between gap-4"
      >
        <p className="text-sm text-destructive">KPI verileri yüklenemedi.</p>
        <button
          type="button"
          onClick={() => void refetch()}
          className={cn(
            "rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium",
            "hover:bg-muted transition-colors",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2",
          )}
        >
          Tekrar dene
        </button>
      </div>
    );
  }

  const returnRate = data?.return_rate ?? 0;
  const returnRateHigh = returnRate > 5;

  return (
    <>
      <KpiCard
        label="Toplam Ciro"
        value={data ? formatTRY(data.total_revenue_cents) : "—"}
        isLoading={isLoading}
      />
      <KpiCard
        label="Sipariş Sayısı"
        value={data ? data.order_count.toLocaleString("tr-TR") : "—"}
        isLoading={isLoading}
      />
      <KpiCard
        label="Ortalama Sepet"
        value={data ? formatTRY(data.avg_basket_cents) : "—"}
        isLoading={isLoading}
      />
      <KpiCard
        label="İade Oranı"
        value={data ? `%${returnRate.toFixed(1)}` : "—"}
        subValue={returnRateHigh ? "Dikkat: yüksek iade oranı" : undefined}
        trend={data ? (returnRateHigh ? "down" : "neutral") : undefined}
        isLoading={isLoading}
        tooltip="İptal edilen veya geri gönderilen siparişlerin toplam siparişe oranı."
      />
    </>
  );
}

// ─── Gauge + Chart row ────────────────────────────────────────────────────────

interface GaugeRowProps {
  period: Period;
}

function GaugeRow({ period }: GaugeRowProps) {
  const { activeProfileId } = useActiveProfile();
  const { data, isLoading } = useQuery({
    queryKey: ["dashboard", "kpis", period, activeProfileId],
    queryFn: () => api.dashboard.kpis(period),
    staleTime: 30_000,
    // The same query is already fired by KpiRow; this will hit the cache
  });

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
      <BereketScoreGauge
        score={data?.bereket.genel ?? 0}
        sub={
          data?.bereket ?? {
            finans: 0,
            operasyon: 0,
            musteri: 0,
            buyume: 0,
            genel: 0,
          }
        }
        isLoading={isLoading}
      />
      <SalesTrendChart />
    </div>
  );
}

// ─── Dashboard Client (root export) ──────────────────────────────────────────

export function DashboardClient() {
  const { dashboardPeriod: period, setDashboardPeriod: setPeriod } = usePageState();

  return (
    <div className="space-y-6">
      {/* Header */}
      <header className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Ana Panel</h1>
          <p className="text-sm text-muted-foreground">
            İşletmenizin anlık performans özeti
          </p>
        </div>
        <PeriodSelector value={period} onChange={setPeriod} />
      </header>

      {/* KPI Cards */}
      <section aria-label="Ana KPI göstergeleri">
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <KpiRow period={period} />
        </div>
      </section>

      {/* Bereket Skoru + Sales Trend */}
      <section aria-label="Bereket Skoru ve satış trendi">
        <GaugeRow period={period} />
      </section>

      {/* Bundle Recommendations */}
      <BundleRecommendationsCard />

      {/* AI Summary */}
      <section aria-label="BereketAI anlık analizi">
        <AiSummaryCard period={period} />
      </section>
    </div>
  );
}
