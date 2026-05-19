"use client";

import { useEffect } from "react";
import { ShieldAlert, RefreshCw, X } from "lucide-react";
import { useOrderRiskStream } from "@/hooks/use-order-risk-stream";
import { cn } from "@/lib/utils";
import type { OrderRead } from "@/lib/api/client";
import { AIOutputWrapper } from "@/components/ui/ai-output-wrapper";

interface Props {
  order: OrderRead;
  open: boolean;
  onClose: () => void;
}

export function OrderRiskModal({ order, open, onClose }: Props) {
  const { text, isStreaming, fetch, reset } = useOrderRiskStream();

  useEffect(() => {
    if (open) {
      void fetch(order.id);
    } else {
      reset();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, order.id]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Risk Analizi"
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
            <ShieldAlert className="mt-0.5 h-5 w-5 text-amber-500" />
            <div>
              <h3 className="text-sm font-semibold">Risk Analizi</h3>
              <p className="text-xs text-muted-foreground">{order.external_id}</p>
            </div>
          </div>
          <div className="flex items-center gap-1">
            {!isStreaming && text && (
              <button
                type="button"
                onClick={() => void fetch(order.id)}
                className={cn(
                  "inline-flex items-center gap-1 rounded-md border border-border bg-card px-2.5 py-1 text-xs",
                  "hover:bg-muted transition",
                )}
              >
                <RefreshCw className="h-3 w-3" />
                Yenile
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              className="rounded-md p-1.5 hover:bg-muted transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              aria-label="Kapat"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </header>

        <AIOutputWrapper>
          <section
            aria-live="polite"
            aria-busy={isStreaming}
            className="flex-1 overflow-y-auto whitespace-pre-wrap rounded-lg border border-border bg-muted/30 p-4 text-sm leading-relaxed"
          >
            {text || (isStreaming ? "" : "Analiz başlatılıyor...")}
            {isStreaming && (
              <span className="ml-0.5 inline-block h-3 w-1.5 animate-pulse bg-amber-500 align-middle" />
            )}
          </section>
        </AIOutputWrapper>
      </article>
    </div>
  );
}
