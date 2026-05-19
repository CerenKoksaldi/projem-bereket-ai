"use client";

import { useEffect } from "react";
import { Zap, RefreshCw, Copy } from "lucide-react";
import { toast } from "sonner";
import { useFinanceAction } from "@/hooks/use-finance-action-stream";
import { cn } from "@/lib/utils";
import type { FinancePeriod } from "./period-selector";
import { AIOutputWrapper } from "@/components/ui/ai-output-wrapper";

interface Props {
  period: FinancePeriod;
}

export function FinanceActionCard({ period }: Props) {
  const { text, isStreaming, fetch, reset } = useFinanceAction(period);

  // Reset stream when period changes so stale content doesn't show
  useEffect(() => {
    reset();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [period]);

  function handleCopy() {
    if (!text.trim()) return;
    navigator.clipboard.writeText(text).then(
      () => toast.success("Plan panoya kopyalandı"),
      () => toast.error("Kopyalama başarısız"),
    );
  }

  const empty = !text.trim() && !isStreaming;

  return (
    <article className="flex flex-col gap-4 rounded-xl border border-border bg-card p-5">
      <header className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-2">
          <Zap className="mt-0.5 h-5 w-5 text-primary" />
          <div>
            <h3 className="text-sm font-semibold">Finansal Aksiyon Planı</h3>
            <p className="text-xs text-muted-foreground">
              Bu dönemin verisine göre yapay zekâ kısa/orta vadeli aksiyon önerileri yazar.
            </p>
          </div>
        </div>
        {!empty && (
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => fetch()}
              disabled={isStreaming}
              className={cn(
                "inline-flex items-center gap-1 rounded-md border border-border bg-card px-2.5 py-1 text-xs",
                "hover:bg-muted transition disabled:opacity-50 disabled:cursor-not-allowed",
              )}
            >
              <RefreshCw className={cn("h-3 w-3", isStreaming && "animate-spin")} />
              Yenile
            </button>
            <button
              type="button"
              onClick={handleCopy}
              disabled={isStreaming || !text.trim()}
              className={cn(
                "inline-flex items-center gap-1 rounded-md border border-border bg-card px-2.5 py-1 text-xs",
                "hover:bg-muted transition disabled:opacity-50 disabled:cursor-not-allowed",
              )}
            >
              <Copy className="h-3 w-3" />
              Kopyala
            </button>
          </div>
        )}
      </header>

      {empty ? (
        <button
          type="button"
          onClick={() => fetch()}
          className={cn(
            "inline-flex items-center justify-center gap-2 self-start rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground",
            "hover:opacity-90 transition",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          )}
        >
          <Zap className="h-4 w-4" />
          Aksiyon Planı Üret
        </button>
      ) : (
        <AIOutputWrapper>
          <section
            aria-live="polite"
            aria-busy={isStreaming}
            className="whitespace-pre-wrap rounded-lg border border-border bg-muted/30 p-4 text-sm leading-relaxed"
          >
            {text}
            {isStreaming && (
              <span className="ml-0.5 inline-block h-3 w-1.5 animate-pulse bg-primary align-middle" />
            )}
          </section>
        </AIOutputWrapper>
      )}
    </article>
  );
}
