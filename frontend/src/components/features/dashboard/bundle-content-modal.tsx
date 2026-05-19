"use client";

import { useEffect } from "react";
import { RefreshCw, X, Package } from "lucide-react";
import type { BundleRecommendation } from "@/lib/api/client";
import { useBundleContent } from "@/hooks/use-bundle-content-stream";
import { cn } from "@/lib/utils";
import { AIOutputWrapper } from "@/components/ui/ai-output-wrapper";

interface Props {
  bundle: BundleRecommendation;
  open: boolean;
  onClose: () => void;
}

export function BundleContentModal({ bundle, open, onClose }: Props) {
  const { text, isStreaming, fetch, reset } = useBundleContent();

  const productIds = bundle.products.map((p) => p.id);
  const productNames = bundle.products.map((p) => p.name).join(", ");

  // Trigger stream when modal opens; clean up when it closes
  useEffect(() => {
    if (open) {
      void fetch(productIds);
    } else {
      reset();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, productIds.join(",")]);

  // Keyboard escape to close
  useEffect(() => {
    if (!open) return;
    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [open, onClose]);

  if (!open) return null;

  const sourceLabel =
    bundle.source === "basket" ? "Gerçek Veri" : "Benzer Ürün";
  const sourceClass =
    bundle.source === "basket"
      ? "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300"
      : "bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-300";

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="bundle-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
    >
      {/* Backdrop */}
      <button
        type="button"
        aria-label="Kapat"
        className="absolute inset-0 bg-black/40 backdrop-blur-sm"
        onClick={onClose}
      />

      <div className="relative flex w-full max-w-lg flex-col gap-4 rounded-xl border border-border bg-card p-6 shadow-2xl">
        {/* Header */}
        <header className="flex items-start justify-between gap-2">
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            <div className="flex items-center gap-2">
              <Package className="h-4 w-4 shrink-0 text-primary" />
              <h2
                id="bundle-modal-title"
                className="text-base font-semibold"
              >
                AI Paket İçeriği
              </h2>
            </div>
            <p
              className="text-xs text-muted-foreground truncate"
              title={productNames}
            >
              {productNames}
            </p>
            <div className="flex items-center gap-2 mt-0.5">
              <span
                className={cn(
                  "inline-flex items-center rounded-full px-2 py-0.5 text-xs font-semibold",
                  sourceClass,
                )}
              >
                {sourceLabel}
              </span>
              <span className="text-xs text-muted-foreground">
                Güven: %{Math.round(bundle.confidence * 100)}
              </span>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className={cn(
              "rounded-md p-2 text-muted-foreground hover:bg-muted hover:text-foreground",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            )}
            aria-label="Kapat"
          >
            <X className="h-4 w-4" />
          </button>
        </header>

        {/* Streaming AI output */}
        <AIOutputWrapper>
          <section
            aria-live="polite"
            aria-busy={isStreaming}
            className="min-h-[160px] whitespace-pre-wrap rounded-lg border border-border bg-card p-3 text-sm leading-relaxed"
          >
            {text || (
              <span className="text-muted-foreground">
                {isStreaming ? "İçerik hazırlanıyor..." : "İçerik bekleniyor..."}
              </span>
            )}
            {isStreaming && text && (
              <span className="ml-0.5 inline-block h-3 w-1.5 animate-pulse bg-amber-500 align-middle" />
            )}
          </section>
        </AIOutputWrapper>

        {/* Footer actions */}
        <footer className="flex items-center justify-end gap-2">
          <button
            type="button"
            onClick={() => fetch(productIds)}
            disabled={isStreaming}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium",
              "hover:bg-muted transition disabled:opacity-50 disabled:cursor-not-allowed",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            )}
          >
            <RefreshCw className={cn("h-3.5 w-3.5", isStreaming && "animate-spin")} />
            Yenile
          </button>
          <button
            type="button"
            onClick={onClose}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-md bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground",
              "hover:opacity-90 transition",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            )}
          >
            Kapat
          </button>
        </footer>
      </div>
    </div>
  );
}
