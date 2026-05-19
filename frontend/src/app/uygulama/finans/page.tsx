"use client";

import { useRouter, useSearchParams, usePathname } from "next/navigation";
import { useUrlMemory } from "@/hooks/use-url-memory";
import {
  PeriodSelector,
  type FinancePeriod,
} from "@/components/features/finance/period-selector";
import { FinanceKpiCards } from "@/components/features/finance/finance-kpi-cards";
import { FinanceBreakdownChart } from "@/components/features/finance/finance-breakdown-chart";
import { ProductFinanceBreakdownTable } from "@/components/features/finance/product-finance-breakdown-table";
import { IdleCapitalCard } from "@/components/features/finance/idle-capital-card";
import { PricingRecommendationsCard } from "@/components/features/finance/pricing-recommendations-card";
import { FinanceActionCard } from "@/components/features/finance/finance-action-card";

export default function FinansPage() {
  useUrlMemory("bereketai:url:finans");
  const router = useRouter();
  const searchParams = useSearchParams();
  const pathname = usePathname();
  const period = (searchParams.get("donem") ?? "30d") as FinancePeriod;

  function setPeriod(val: FinancePeriod) {
    const params = new URLSearchParams(searchParams.toString());
    if (val === "30d") {
      params.delete("donem");
    } else {
      params.set("donem", val);
    }
    router.replace(`${pathname}?${params.toString()}`, { scroll: false });
  }

  return (
    <div className="space-y-6">
      {/* Header with period selector */}
      <header className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">
            Finans Merkezi
          </h1>
          <p className="text-muted-foreground">
            Gelir/gider analizi, nakit akışı ve kâr marjı hesapları.
          </p>
        </div>
        <PeriodSelector value={period} onChange={setPeriod} />
      </header>

      {/* KPI overview */}
      <FinanceKpiCards period={period} />

      {/* Revenue breakdown chart */}
      <FinanceBreakdownChart period={period} />

      {/* Product-level profit breakdown */}
      <ProductFinanceBreakdownTable period={period} />

      {/* Two-column: Idle capital + Pricing */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <IdleCapitalCard />
        <PricingRecommendationsCard />
      </div>

      {/* AI Action Plan */}
      <FinanceActionCard period={period} />
    </div>
  );
}
