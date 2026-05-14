"use client";

import { Zap } from "lucide-react";
import { useCompetitorStrategy } from "@/hooks/use-competitor-strategy";
import { cn } from "@/lib/utils";

export interface StrategyCardProps {
  productId: number;
}

function SummarySkeleton() {
  return (
    <div aria-hidden="true" className="animate-pulse space-y-2">
      <div className="h-3.5 w-full rounded-md bg-muted" />
      <div className="h-3.5 w-[88%] rounded-md bg-muted" />
      <div className="h-3.5 w-[72%] rounded-md bg-muted" />
    </div>
  );
}

export function StrategyCard({ productId }: StrategyCardProps) {
  const { text, isStreaming, fetch, reset } = useCompetitorStrategy(productId);

  const hasText = text.length > 0;
  const isIdle = !hasText && !isStreaming;

  function handleFetch() {
    reset();
    fetch();
  }

  return (
    <article
      className="rounded-xl border border-border bg-card p-5"
      aria-label="AI rakip strateji analizi"
      data-testid="strategy-card"
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-foreground">
          AI Strateji Önerisi
        </h2>

        {!isIdle && !isStreaming && (
          <button
            type="button"
            onClick={handleFetch}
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

      {/* Initial idle state */}
      {isIdle && (
        <div className="flex flex-col items-start gap-3">
          <p className="text-sm text-muted-foreground">
            AI rakip konumunuzu analiz edip strateji önerir
          </p>
          <button
            type="button"
            onClick={handleFetch}
            className={cn(
              "inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground",
              "hover:bg-primary/90 transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2",
              "disabled:pointer-events-none disabled:opacity-50",
            )}
          >
            <Zap className="h-4 w-4" aria-hidden />
            Strateji Al
          </button>
        </div>
      )}

      {/* Loading skeleton — streaming but no text yet */}
      {isStreaming && !hasText && <SummarySkeleton />}

      {/* Streaming or completed text */}
      {hasText && (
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
