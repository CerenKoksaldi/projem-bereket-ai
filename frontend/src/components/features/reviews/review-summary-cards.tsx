"use client";

import { useQuery } from "@tanstack/react-query";
import { Star } from "lucide-react";
import { api } from "@/lib/api/client";
import { KpiCard } from "@/components/features/dashboard/kpi-card";
import { InfoTooltip } from "@/components/ui/info-tooltip";
import { cn } from "@/lib/utils";

const SENTIMENT_LABELS: Record<string, string> = {
  pozitif: "Pozitif",
  negatif: "Negatif",
  nötr: "Nötr",
  notr: "Nötr",
  positive: "Pozitif",
  negative: "Negatif",
  neutral: "Nötr",
};

const SENTIMENT_COLORS: Record<string, string> = {
  pozitif: "bg-emerald-500",
  positive: "bg-emerald-500",
  negatif: "bg-red-500",
  negative: "bg-red-500",
  nötr: "bg-amber-500",
  notr: "bg-amber-500",
  neutral: "bg-amber-500",
};

function sentimentLabel(s: string): string {
  return SENTIMENT_LABELS[s.toLowerCase()] ?? s;
}

function sentimentColor(s: string): string {
  return SENTIMENT_COLORS[s.toLowerCase()] ?? "bg-muted-foreground";
}

export function ReviewSummaryCards() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["reviews", "summary"],
    queryFn: () => api.reviews.summary(),
    staleTime: 60_000,
  });

  if (isError) {
    return (
      <div
        role="alert"
        className="rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive"
      >
        Yorum özeti yüklenemedi.
      </div>
    );
  }

  const totalSentiment = data?.sentiment_counts.reduce((s, c) => s + c.count, 0) ?? 0;

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
      <KpiCard
        label="Toplam Yorum"
        value={data ? data.total.toLocaleString("tr-TR") : "—"}
        subValue={
          data
            ? `Yanıt oranı %${(data.reply_rate * 100).toFixed(0)}`
            : undefined
        }
        isLoading={isLoading}
      />
      <article
        className={cn(
          "rounded-xl border border-border bg-card p-5 flex flex-col gap-2",
          isLoading && "animate-pulse",
        )}
      >
        <span className="flex items-center gap-1 text-xs font-medium text-muted-foreground">
          Ortalama Puan
          <InfoTooltip
            ariaLabel="Ortalama Puan açıklaması"
            content="Analiz edilen son 30 günün ortalama müşteri memnuniyet puanı (5 üzerinden)."
          />
        </span>
        <div className="flex items-baseline gap-2">
          <p className="text-2xl font-bold tracking-tight">
            {data ? data.avg_rating.toFixed(2) : "—"}
          </p>
          <Star className="h-4 w-4 fill-amber-400 text-amber-400" />
        </div>
        <span className="text-xs text-muted-foreground">5 üzerinden</span>
      </article>
      <article className="rounded-xl border border-border bg-card p-5 flex flex-col gap-3">
        <span className="text-xs font-medium text-muted-foreground">
          Duygu Dağılımı
        </span>
        {totalSentiment === 0 ? (
          <span className="text-sm text-muted-foreground">—</span>
        ) : (
          <>
            <div className="flex h-3 overflow-hidden rounded-full bg-muted">
              {data?.sentiment_counts.map((c) => {
                const pct = (c.count / totalSentiment) * 100;
                return (
                  <div
                    key={c.sentiment}
                    className={sentimentColor(c.sentiment)}
                    style={{ width: `${pct}%` }}
                    aria-label={`${sentimentLabel(c.sentiment)}: ${c.count}`}
                  />
                );
              })}
            </div>
            <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs">
              {data?.sentiment_counts.map((c) => (
                <span key={c.sentiment} className="inline-flex items-center gap-1">
                  <span className={cn("h-2 w-2 rounded-full", sentimentColor(c.sentiment))} />
                  {sentimentLabel(c.sentiment)}{" "}
                  <span className="text-muted-foreground">({c.count})</span>
                </span>
              ))}
            </div>
          </>
        )}
      </article>
    </div>
  );
}
