"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api/client";

export function ReviewRatingDistributionChart() {
  const { data, isLoading } = useQuery({
    queryKey: ["reviews", "summary"],
    queryFn: () => api.reviews.summary(),
    staleTime: 60_000,
  });

  if (isLoading) {
    return (
      <div
        aria-hidden
        className="h-64 animate-pulse rounded-xl border border-border bg-card"
      />
    );
  }

  const chartData =
    data?.rating_distribution.map((r) => ({
      rating: `${r.rating}★`,
      count: r.count,
    })) ?? [];

  return (
    <article className="rounded-xl border border-border bg-card p-5">
      <header className="mb-4">
        <h3 className="text-sm font-semibold">Yıldız Dağılımı</h3>
        <p className="text-xs text-muted-foreground">Her puan kategorisindeki yorum sayısı</p>
      </header>
      <div className="h-56" aria-label="Yıldız puanı dağılım grafiği">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
            <XAxis dataKey="rating" tick={{ fontSize: 12 }} />
            <YAxis tick={{ fontSize: 12 }} allowDecimals={false} />
            <Tooltip
              cursor={{ fill: "rgba(0,0,0,0.04)" }}
              formatter={(v) => [Number(v).toLocaleString("tr-TR"), "Yorum"]}
            />
            <Bar dataKey="count" fill="hsl(var(--primary))" radius={[6, 6, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </article>
  );
}
