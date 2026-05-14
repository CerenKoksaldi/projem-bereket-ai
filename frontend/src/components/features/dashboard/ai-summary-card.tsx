"use client";

import { cn } from "@/lib/utils";
import { useDashboardSummary } from "@/hooks/use-dashboard-summary";

export interface AiSummaryCardProps {
  period: string;
}

function SummarySkeleton() {
  return (
    <div aria-hidden="true" className="animate-pulse space-y-2">
      <div className="h-3.5 w-full rounded-md bg-muted" />
      <div className="h-3.5 w-[90%] rounded-md bg-muted" />
      <div className="h-3.5 w-[75%] rounded-md bg-muted" />
    </div>
  );
}

export function AiSummaryCard({ period }: AiSummaryCardProps) {
  const { text, isStreaming, retry } = useDashboardSummary(period);

  const isEmpty = !text && !isStreaming;

  return (
    <article
      className="rounded-xl border border-border bg-card p-5"
      aria-label="BereketAI anlık analizi"
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-foreground">
          BereketAI Anlık Analiz
        </h2>
        {!isStreaming && (
          <button
            type="button"
            onClick={retry}
            className={cn(
              "text-xs text-muted-foreground underline underline-offset-2",
              "hover:text-foreground transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 rounded",
            )}
          >
            Yenile
          </button>
        )}
      </div>

      {/* Empty / initial state — no text and actively streaming = show skeleton */}
      {isEmpty && <SummarySkeleton />}

      {/* Show skeleton while streaming but nothing received yet */}
      {isStreaming && !text && <SummarySkeleton />}

      {/* Accumulated text — visible during AND after streaming */}
      {text && (
        <p
          className="whitespace-pre-wrap text-sm leading-relaxed text-foreground"
          aria-live="polite"
          aria-atomic="false"
        >
          {text}
          {isStreaming && (
            <span
              className="ml-0.5 inline-block h-[1em] w-[2px] animate-pulse bg-foreground align-middle"
              aria-hidden="true"
            />
          )}
        </p>
      )}
    </article>
  );
}
