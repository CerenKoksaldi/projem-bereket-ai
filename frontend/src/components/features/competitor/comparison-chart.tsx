"use client";

import { useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Cell,
  ResponsiveContainer,
} from "recharts";
import type { CompetitorMatchResult } from "@/lib/api/client";
import { formatTRY } from "@/lib/utils";
import { cn } from "@/lib/utils";

export interface ComparisonChartProps {
  result: CompetitorMatchResult;
}

function sourceSiteLabel(sourceSite: string): string {
  return (sourceSite.split(".")[0] ?? sourceSite).toUpperCase();
}

interface ChartEntry {
  name: string;
  price: number;
  rating: number | null;
  isOurs: boolean;
  priceDiffCents: number;
}

function CustomTooltip({ entry }: { entry: ChartEntry }) {
  return (
    <div className="rounded-lg border border-border bg-card px-3 py-2 text-sm shadow-md">
      <p className="font-semibold text-foreground">{entry.name}</p>
      <p className="text-muted-foreground">
        Fiyat:{" "}
        <span className="font-mono text-foreground">
          {formatTRY(entry.price * 100)}
        </span>
      </p>
      {entry.rating !== null && (
        <p className="text-muted-foreground">
          Puan:{" "}
          <span className="font-mono text-foreground">
            {entry.rating.toFixed(1)} / 5
          </span>
        </p>
      )}
    </div>
  );
}

function PriceDiffBadge({ priceDiffCents }: { priceDiffCents: number }) {
  if (priceDiffCents === 0) return null;
  // price_diff = rakip_fiyat - bizim_fiyat
  // > 0 → rakip daha pahalı → biz daha ucuzuz
  const weAreCheaper = priceDiffCents > 0;
  const absDiff = Math.abs(priceDiffCents);
  return (
    <span
      className={cn(
        "inline-block rounded px-1.5 py-0.5 text-[10px] font-semibold leading-tight",
        weAreCheaper
          ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
          : "bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300",
      )}
    >
      {formatTRY(absDiff)} {weAreCheaper ? "Rakipten Ucuz" : "Rakipten Pahalı"}
    </span>
  );
}

function StarRating({ rating }: { rating: number }) {
  const full = Math.round(rating);
  return (
    <span aria-label={`${rating.toFixed(1)} yıldız`} className="text-xs">
      {Array.from({ length: 5 }, (_, i) => (
        <span
          key={i}
          className={i < full ? "text-amber-400" : "text-muted-foreground/30"}
        >
          ★
        </span>
      ))}
      <span className="ml-1 text-muted-foreground">{rating.toFixed(1)}</span>
    </span>
  );
}

export function ComparisonChart({ result }: ComparisonChartProps) {
  const { our_product, competitors } = result;

  // Hover'lanan çubuğun verisini tutan state.
  // Bar.onMouseEnter(data) Recharts'tan gelen dinamik data nesnesidir —
  // chartData[0] gibi sabit bir indeks değil, her bar için ayrı tetiklenir.
  const [hoveredEntry, setHoveredEntry] = useState<ChartEntry | null>(null);

  const chartData: ChartEntry[] = [
    {
      name: "⭐ Bizim",
      price: our_product.price_cents / 100,
      rating: our_product.rating_avg,
      isOurs: true,
      priceDiffCents: 0,
    },
    ...competitors.map((c) => ({
      name: sourceSiteLabel(c.source_site),
      price: c.price_cents / 100,
      rating: c.rating_avg,
      isOurs: false,
      priceDiffCents: c.price_diff_cents,
    })),
  ];

  return (
    <div className="space-y-6" data-testid="comparison-chart">
      {/* Bar chart */}
      <div className="rounded-xl border border-border bg-card p-5">
        <h2 className="mb-4 text-sm font-semibold text-foreground">
          Fiyat Karşılaştırması
        </h2>
        <ResponsiveContainer width="100%" height={220}>
          <BarChart
            data={chartData}
            margin={{ top: 4, right: 8, left: 8, bottom: 4 }}
          >
            <XAxis
              dataKey="name"
              tick={{ fontSize: 11 }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              tickFormatter={(v: number) =>
                new Intl.NumberFormat("tr-TR", {
                  style: "currency",
                  currency: "TRY",
                  minimumFractionDigits: 0,
                  maximumFractionDigits: 0,
                  notation: "compact",
                }).format(v)
              }
              tick={{ fontSize: 11 }}
              axisLine={false}
              tickLine={false}
              width={56}
            />
            {/*
              Tooltip animasyonu kapalı — animasyon açıkken Recharts
              önceki payload'ı fade-out süresi boyunca tutarak stale
              veri gösteriyor. İçerik, hoveredEntry state'inden okunur;
              bu state Bar.onMouseEnter ile her bar geçişinde güncellenir.
            */}
            <Tooltip
              isAnimationActive={false}
              content={({ active }) => {
                if (!active || !hoveredEntry) return null;
                return <CustomTooltip entry={hoveredEntry} />;
              }}
            />
            <Bar
              dataKey="price"
              radius={[4, 4, 0, 0]}
              onMouseEnter={(data) => setHoveredEntry(data as unknown as ChartEntry)}
              onMouseLeave={() => setHoveredEntry(null)}
            >
              {chartData.map((entry, index) => (
                <Cell
                  key={`cell-${index}`}
                  fill={
                    entry.isOurs
                      ? "hsl(var(--primary))"
                      : "hsl(var(--muted-foreground))"
                  }
                  fillOpacity={entry.isOurs ? 1 : 0.55}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>

        {/* Diff badges row */}
        <div className="mt-3 flex flex-wrap gap-2">
          {competitors.map((c) => (
            <div
              key={c.id}
              className="flex items-center gap-1.5 text-xs text-muted-foreground"
            >
              <span>{sourceSiteLabel(c.source_site)}:</span>
              <PriceDiffBadge priceDiffCents={c.price_diff_cents} />
            </div>
          ))}
        </div>
      </div>

      {/* Competitor cards grid */}
      {competitors.length > 0 && (
        <div>
          <h2 className="mb-3 text-sm font-semibold text-foreground">
            Rakip Ürünler
          </h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {competitors.map((c) => (
              <article
                key={c.id}
                className="rounded-xl border border-border bg-card p-4 space-y-2"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded-full border border-border bg-muted px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
                    {sourceSiteLabel(c.source_site)}
                  </span>
                  <PriceDiffBadge priceDiffCents={c.price_diff_cents} />
                </div>

                <p
                  className="line-clamp-2 text-sm font-medium text-foreground"
                  title={c.product_name}
                >
                  {c.product_name}
                </p>

                <p className="font-mono text-base font-semibold text-foreground">
                  {formatTRY(c.price_cents)}
                </p>

                {c.rating_avg !== null && (
                  <StarRating rating={c.rating_avg} />
                )}

                {c.materials.length > 0 && (
                  <p className="text-xs text-muted-foreground">
                    <span className="font-medium">Malzeme:</span>{" "}
                    {c.materials.join(", ")}
                  </p>
                )}

                {c.scent && (
                  <p className="text-xs text-muted-foreground">
                    <span className="font-medium">Koku:</span> {c.scent}
                  </p>
                )}
              </article>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
