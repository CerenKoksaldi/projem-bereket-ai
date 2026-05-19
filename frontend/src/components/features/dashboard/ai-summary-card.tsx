"use client";

import { Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";
import { useDashboardInsight } from "@/hooks/use-dashboard-insight";
import { AIOutputWrapper } from "@/components/ui/ai-output-wrapper";

export interface AiSummaryCardProps {
  /**
   * Period selector value (kept on the props for backward compatibility with
   * existing callers — the Insight Engine itself does not branch on period).
   */
  period?: string;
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

export function AiSummaryCard(_props: AiSummaryCardProps) {
  const { text, isStreaming, retry } = useDashboardInsight();

  const isEmpty = !text && !isStreaming;

  return (
    <article
      className="rounded-xl border border-border bg-card p-5"
      aria-label="BereketAI stratejik çıkarımı"
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="flex items-center gap-1.5 text-sm font-semibold text-foreground">
          <Sparkles className="h-4 w-4 text-primary" aria-hidden />
          BereketAI Stratejik Çıkarımı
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

      {isEmpty && <SummarySkeleton />}
      {isStreaming && !text && <SummarySkeleton />}

      {text && (
        <AIOutputWrapper>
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
        </AIOutputWrapper>
      )}
    </article>
  );
}
