"use client";

import { ForecastBriefCard } from "@/components/features/forecast/forecast-brief-card";
import { StockoutRiskList } from "@/components/features/forecast/stockout-risk-list";
import { ChurnRiskList } from "@/components/features/forecast/churn-risk-list";
import { CashFlowForecastChart } from "@/components/features/forecast/cashflow-forecast-chart";
import { DemandForecastChart } from "@/components/features/forecast/demand-forecast-chart";
import { SafetyStockTable } from "@/components/features/forecast/safety-stock-table";

export function OngoruClient() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">Öngörü Merkezi</h1>
        <p className="text-sm text-muted-foreground">
          Stok-out, müşteri kaybı, nakit akış ve talep tahminleri tek panelde.
        </p>
      </header>

      <ForecastBriefCard />

      <div className="grid gap-6 lg:grid-cols-2">
        <StockoutRiskList />
        <ChurnRiskList />
      </div>

      <SafetyStockTable />

      <CashFlowForecastChart />

      <DemandForecastChart />
    </div>
  );
}
