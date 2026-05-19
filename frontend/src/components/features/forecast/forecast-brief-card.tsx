"use client";

import { Sparkles, RefreshCw, Copy } from "lucide-react";
import { toast } from "sonner";
import { useForecastBrief } from "@/hooks/use-forecast-brief-stream";
import { cn } from "@/lib/utils";
import { AIOutputWrapper } from "@/components/ui/ai-output-wrapper";

export function ForecastBriefCard() {
  const { text, isStreaming, fetch, reset } = useForecastBrief();

  function handleCopy() {
    if (!text.trim()) return;
    navigator.clipboard.writeText(text).then(
      () => toast.success("Özet panoya kopyalandı"),
      () => toast.error("Kopyalama başarısız"),
    );
  }

  function handleRefresh() {
    reset();
    void fetch();
  }

  const empty = !text.trim() && !isStreaming;

  return (
    <article className="flex flex-col gap-4 rounded-xl border border-border bg-card p-5">
      <header className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-2">
          <Sparkles className="mt-0.5 h-5 w-5 text-primary" aria-hidden />
          <div>
            <h3 className="text-sm font-semibold">Yapay Zeka Öngörü Özeti</h3>
            <p className="text-xs text-muted-foreground">
              Tüm tahminlerinizin yapay zekâ özetini görün.
            </p>
          </div>
        </div>
        {!empty && (
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={handleRefresh}
              disabled={isStreaming}
              className={cn(
                "inline-flex items-center gap-1 rounded-md border border-border bg-card px-2.5 py-1 text-xs",
                "hover:bg-muted transition disabled:cursor-not-allowed disabled:opacity-50",
              )}
              aria-label="Öngörü özetini yenile"
            >
              <RefreshCw
                className={cn("h-3 w-3", isStreaming && "animate-spin")}
                aria-hidden
              />
              Yenile
            </button>
            <button
              type="button"
              onClick={handleCopy}
              disabled={isStreaming || !text.trim()}
              className={cn(
                "inline-flex items-center gap-1 rounded-md border border-border bg-card px-2.5 py-1 text-xs",
                "hover:bg-muted transition disabled:cursor-not-allowed disabled:opacity-50",
              )}
              aria-label="Öngörü özetini kopyala"
            >
              <Copy className="h-3 w-3" aria-hidden />
              Kopyala
            </button>
          </div>
        )}
      </header>

      {empty ? (
        <button
          type="button"
          onClick={() => void fetch()}
          className={cn(
            "inline-flex items-center justify-center gap-2 self-start rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground",
            "hover:opacity-90 transition",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          )}
        >
          <Sparkles className="h-4 w-4" aria-hidden />
          Öngörü Özeti Üret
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
              <span
                className="ml-0.5 inline-block h-3 w-1.5 animate-pulse bg-primary align-middle"
                aria-hidden
              />
            )}
          </section>
        </AIOutputWrapper>
      )}
    </article>
  );
}
