"use client";

import { Sparkles, MessageSquareWarning } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { cn } from "@/lib/utils";

interface Props {
  productId: number;
}

function SummarySkeleton() {
  return (
    <div className="space-y-2" aria-hidden="true">
      <div className="h-3 w-full animate-pulse rounded bg-muted/70" />
      <div className="h-3 w-[80%] animate-pulse rounded bg-muted/70" />
    </div>
  );
}

export function ReviewAiSummaryCard({ productId }: Props) {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["reviews", "ai-analysis", productId],
    queryFn: () => api.reviews.aiAnalysis(productId),
    staleTime: 5 * 60_000,
    retry: 1,
  });

  return (
    <section
      aria-label="AI yorum özeti"
      className={cn(
        "rounded-xl border border-border bg-gradient-to-br from-purple-50 to-blue-50 p-4",
        "dark:from-purple-950/30 dark:to-blue-950/30",
      )}
    >
      <header className="mb-2 flex items-center gap-1.5">
        <Sparkles className="h-3.5 w-3.5 text-primary" aria-hidden />
        <h3 className="text-xs font-semibold uppercase tracking-wide text-foreground">
          AI Yorum Özeti
        </h3>
      </header>

      {isLoading && <SummarySkeleton />}

      {isError && (
        <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
          <MessageSquareWarning className="h-3.5 w-3.5" aria-hidden />
          Yorum analizi yüklenemedi.
        </p>
      )}

      {data && data.status === "insufficient_data" && (
        <p className="text-xs leading-relaxed text-muted-foreground">
          Bu üründe son 30 günde yeterli yorum yok ({data.review_count} yorum).
        </p>
      )}

      {data && data.status === "ok" && data.text && (
        <p className="text-sm leading-relaxed text-foreground">{data.text}</p>
      )}
    </section>
  );
}
