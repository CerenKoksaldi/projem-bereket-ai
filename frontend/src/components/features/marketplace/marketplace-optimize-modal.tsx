"use client";

import { useEffect } from "react";
import { RefreshCw, X, Store } from "lucide-react";
import { useMarketplaceOptimizeStream } from "@/hooks/use-marketplace-optimize-stream";
import { cn } from "@/lib/utils";
import { AIOutputWrapper } from "@/components/ui/ai-output-wrapper";

interface Props {
  open: boolean;
  productId: number | null;
  productName: string;
  onClose: () => void;
}

export function MarketplaceOptimizeModal({
  open,
  productId,
  productName,
  onClose,
}: Props) {
  const { text, isStreaming, fetch, reset } = useMarketplaceOptimizeStream();

  useEffect(() => {
    if (open && productId !== null) {
      void fetch(productId);
    } else {
      reset();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, productId]);

  useEffect(() => {
    if (!open) return;
    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [open, onClose]);

  if (!open || productId === null) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="optimize-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
    >
      <div
        className="absolute inset-0 bg-black/40 backdrop-blur-sm"
        onClick={onClose}
        aria-hidden
      />
      <article className="relative z-10 flex max-h-[85vh] w-full max-w-lg flex-col gap-4 overflow-hidden rounded-2xl border border-border bg-card p-6 shadow-2xl">
        <header className="flex items-start justify-between gap-2">
          <div className="flex items-start gap-2">
            <Store className="mt-0.5 h-5 w-5 text-primary" aria-hidden />
            <div>
              <h3
                id="optimize-modal-title"
                className="text-sm font-semibold"
              >
                Pazaryeri Optimizasyon Önerisi
              </h3>
              <p className="text-xs text-muted-foreground">{productName}</p>
            </div>
          </div>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => productId !== null && void fetch(productId)}
              disabled={isStreaming}
              className={cn(
                "inline-flex items-center gap-1 rounded-md border border-border bg-card px-2.5 py-1 text-xs",
                "hover:bg-muted transition disabled:opacity-50 disabled:cursor-not-allowed",
              )}
              aria-label="Yenile"
            >
              <RefreshCw
                className={cn("h-3 w-3", isStreaming && "animate-spin")}
                aria-hidden
              />
              Yenile
            </button>
            <button
              type="button"
              onClick={onClose}
              className="rounded-md p-1.5 hover:bg-muted transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              aria-label="Kapat"
            >
              <X className="h-4 w-4" aria-hidden />
            </button>
          </div>
        </header>

        <AIOutputWrapper>
          <section
            aria-live="polite"
            aria-busy={isStreaming}
            className="flex-1 overflow-y-auto whitespace-pre-wrap rounded-lg border border-border bg-muted/30 p-4 text-sm leading-relaxed"
          >
            {text || (isStreaming ? "" : "Analiz başlatılıyor…")}
            {isStreaming && (
              <span
                className="ml-0.5 inline-block h-3 w-1.5 animate-pulse bg-primary align-middle"
                aria-hidden
              />
            )}
          </section>
        </AIOutputWrapper>
      </article>
    </div>
  );
}
