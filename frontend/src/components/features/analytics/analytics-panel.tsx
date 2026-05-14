"use client";

import {
  Bar,
  BarChart,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useQuery } from "@tanstack/react-query";
import { TrendingUp, Star, ShoppingBag, BarChart2 } from "lucide-react";
import { api, type AnalyticsData } from "@/lib/api/client";
import { cn } from "@/lib/utils";

// ─── Formatters ───────────────────────────────────────────────────────────────

function formatTL(cents: number): string {
  return new Intl.NumberFormat("tr-TR", {
    style: "currency",
    currency: "TRY",
    maximumFractionDigits: 0,
  }).format(cents / 100);
}

function shortDate(iso: string): string {
  // "2026-05-14" → "14 May"
  const [, month, day] = iso.split("-");
  const months = ["", "Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
  return `${parseInt(day)} ${months[parseInt(month)]}`;
}

// ─── Sub-components ───────────────────────────────────────────────────────────

function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
      {children}
    </h3>
  );
}

function MiniKpis({ data }: { data: AnalyticsData }) {
  const totalRevenue = data.daily_sales.reduce((s, d) => s + d.total_cents, 0);
  const totalOrders = data.daily_sales.reduce((s, d) => s + d.order_count, 0);
  const avgRating =
    data.rating_distribution.reduce((s, r) => s + r.rating * r.count, 0) /
    (data.rating_distribution.reduce((s, r) => s + r.count, 0) || 1);

  return (
    <div className="grid grid-cols-3 gap-2">
      {[
        { icon: TrendingUp, label: "30g Ciro", value: formatTL(totalRevenue) },
        { icon: ShoppingBag, label: "Sipariş", value: totalOrders.toString() },
        { icon: Star, label: "Ort. Puan", value: avgRating.toFixed(1) },
      ].map(({ icon: Icon, label, value }) => (
        <div
          key={label}
          className="flex flex-col gap-1 rounded-lg border border-border bg-muted/30 p-2.5"
        >
          <div className="flex items-center gap-1 text-muted-foreground">
            <Icon className="h-3 w-3" aria-hidden />
            <span className="text-[10px] leading-none">{label}</span>
          </div>
          <span className="truncate text-sm font-semibold tabular-nums">{value}</span>
        </div>
      ))}
    </div>
  );
}

function DailySalesChart({ data }: { data: AnalyticsData }) {
  // Sample every other day if > 20 points to keep labels readable
  const points = data.daily_sales.map((d) => ({
    date: shortDate(d.date),
    ciro: Math.round(d.total_cents / 100),
  }));

  return (
    <div>
      <SectionTitle>Günlük Satış (30 Gün)</SectionTitle>
      <div className="mt-2 h-32">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
            <XAxis
              dataKey="date"
              tick={{ fontSize: 9 }}
              interval="preserveStartEnd"
              tickLine={false}
              axisLine={false}
            />
            <YAxis
              tick={{ fontSize: 9 }}
              tickFormatter={(v) => `${(v / 1000).toFixed(0)}k`}
              tickLine={false}
              axisLine={false}
            />
            <Tooltip
              formatter={(v) => [formatTL((Number(v) || 0) * 100), "Ciro"]}
              contentStyle={{ fontSize: 11 }}
            />
            <Line
              type="monotone"
              dataKey="ciro"
              stroke="hsl(var(--primary))"
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 3 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

function CategoryChart({ data }: { data: AnalyticsData }) {
  const points = data.sales_by_category.slice(0, 6).map((c) => ({
    category: c.category.length > 12 ? c.category.slice(0, 12) + "…" : c.category,
    ciro: Math.round(c.total_cents / 100),
  }));

  return (
    <div>
      <SectionTitle>Kategoriye Göre Satış</SectionTitle>
      <div className="mt-2 h-36">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={points}
            layout="vertical"
            margin={{ top: 0, right: 4, left: 0, bottom: 0 }}
          >
            <XAxis
              type="number"
              tick={{ fontSize: 9 }}
              tickFormatter={(v) => `${(v / 1000).toFixed(0)}k`}
              tickLine={false}
              axisLine={false}
            />
            <YAxis
              dataKey="category"
              type="category"
              tick={{ fontSize: 9 }}
              tickLine={false}
              axisLine={false}
              width={72}
            />
            <Tooltip
              formatter={(v) => [formatTL((Number(v) || 0) * 100), "Ciro"]}
              contentStyle={{ fontSize: 11 }}
            />
            <Bar
              dataKey="ciro"
              fill="hsl(var(--primary))"
              radius={[0, 3, 3, 0]}
              opacity={0.85}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

function TopProductsList({ data }: { data: AnalyticsData }) {
  return (
    <div>
      <SectionTitle>En Çok Satan 5 Ürün</SectionTitle>
      <ol className="mt-2 space-y-1.5">
        {data.top_products.map((p, i) => (
          <li key={p.name} className="flex items-center gap-2">
            <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-primary/10 text-[10px] font-bold text-primary">
              {i + 1}
            </span>
            <span className="flex-1 truncate text-xs">{p.name}</span>
            <span className="shrink-0 text-xs font-medium tabular-nums text-muted-foreground">
              {p.total_quantity} adet
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}

function RatingChart({ data }: { data: AnalyticsData }) {
  const points = data.rating_distribution.map((r) => ({
    puan: `${r.rating}★`,
    adet: r.count,
  }));

  return (
    <div>
      <SectionTitle>Değerlendirme Dağılımı</SectionTitle>
      <div className="mt-2 h-24">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={points} margin={{ top: 0, right: 4, left: -24, bottom: 0 }}>
            <XAxis dataKey="puan" tick={{ fontSize: 10 }} tickLine={false} axisLine={false} />
            <YAxis tick={{ fontSize: 9 }} tickLine={false} axisLine={false} />
            <Tooltip contentStyle={{ fontSize: 11 }} />
            <Bar dataKey="adet" fill="hsl(var(--primary))" radius={[3, 3, 0, 0]} opacity={0.85} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

// ─── Skeleton ─────────────────────────────────────────────────────────────────

function AnalyticsSkeleton() {
  return (
    <div className="space-y-5 animate-pulse">
      <div className="grid grid-cols-3 gap-2">
        {[1, 2, 3].map((i) => (
          <div key={i} className="h-14 rounded-lg bg-muted" />
        ))}
      </div>
      <div className="h-36 rounded-lg bg-muted" />
      <div className="h-40 rounded-lg bg-muted" />
      <div className="h-28 rounded-lg bg-muted" />
    </div>
  );
}

// ─── Panel ────────────────────────────────────────────────────────────────────

export function AnalyticsPanel() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["analytics"],
    queryFn: () => api.analytics.get(),
    staleTime: 60_000,
    refetchOnWindowFocus: false,
  });

  return (
    <aside
      aria-label="Görsel analiz paneli"
      className={cn(
        "flex w-80 xl:w-96 shrink-0 flex-col gap-5 overflow-y-auto",
        "rounded-xl border border-border bg-card/50 p-4",
        "scrollbar-thin",
      )}
    >
      {/* Header */}
      <div className="flex items-center gap-2">
        <BarChart2 className="h-4 w-4 text-primary" aria-hidden />
        <h2 className="text-sm font-semibold">Görsel Analiz</h2>
      </div>

      {isLoading && <AnalyticsSkeleton />}

      {isError && (
        <p className="text-sm text-destructive">
          Analiz verileri yüklenemedi.
        </p>
      )}

      {data && (
        <>
          <MiniKpis data={data} />
          <DailySalesChart data={data} />
          <CategoryChart data={data} />
          <TopProductsList data={data} />
          <RatingChart data={data} />
        </>
      )}
    </aside>
  );
}
