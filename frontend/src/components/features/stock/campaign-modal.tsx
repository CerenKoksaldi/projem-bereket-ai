"use client";

import { useEffect } from "react";
import { Copy, RefreshCw, X, Sparkles } from "lucide-react";
import { toast } from "sonner";
import type { CampaignOccasion } from "@/lib/api/client";
import { useStockCampaign } from "@/hooks/use-stock-campaign-stream";
import { cn } from "@/lib/utils";
import { AIOutputWrapper } from "@/components/ui/ai-output-wrapper";

interface Props {
  occasion: CampaignOccasion | null;
  onClose: () => void;
}

export function CampaignModal({ occasion, onClose }: Props) {
  const name = occasion?.name ?? null;
  const { text, isStreaming, fetch, reset } = useStockCampaign(name);

  useEffect(() => {
    if (occasion) fetch();
    return () => {
      reset();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [occasion?.name]);

  useEffect(() => {
    if (!occasion) return;
    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [occasion, onClose]);

  if (!occasion) return null;

  function handleCopy() {
    if (!text.trim()) return;
    navigator.clipboard.writeText(text).then(
      () => toast.success("İçerik panoya kopyalandı"),
      () => toast.error("Kopyalama başarısız"),
    );
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="campaign-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
    >
      <button
        type="button"
        aria-label="Kapat"
        className="absolute inset-0 bg-black/40 backdrop-blur-sm"
        onClick={onClose}
      />
      <div className="relative flex w-full max-w-xl flex-col gap-4 rounded-xl border border-border bg-card p-6 shadow-2xl">
        <header className="flex items-start justify-between gap-2">
          <div className="flex items-start gap-2">
            <Sparkles className="mt-1 h-5 w-5 text-primary" />
            <div>
              <h2 id="campaign-modal-title" className="text-lg font-semibold">
                {occasion.name} Kampanya Brief
              </h2>
              <p className="text-xs text-muted-foreground">
                {occasion.days_until} gün sonra · {occasion.date}
              </p>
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

        <AIOutputWrapper>
          <section
            aria-live="polite"
            aria-busy={isStreaming}
            className="min-h-[220px] whitespace-pre-wrap rounded-lg border border-border bg-card p-4 text-sm leading-relaxed"
          >
            {text || (
              <span className="text-muted-foreground">
                {isStreaming ? "İçerik hazırlanıyor..." : "İçerik bekleniyor..."}
              </span>
            )}
            {isStreaming && text && (
              <span className="ml-0.5 inline-block h-3 w-1.5 animate-pulse bg-primary align-middle" />
            )}
          </section>
        </AIOutputWrapper>

        <footer className="flex items-center justify-end gap-2">
          <button
            type="button"
            onClick={() => fetch()}
            disabled={isStreaming}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium",
              "hover:bg-muted transition disabled:opacity-50 disabled:cursor-not-allowed",
            )}
          >
            <RefreshCw className={cn("h-3.5 w-3.5", isStreaming && "animate-spin")} />
            Yenile
          </button>
          <button
            type="button"
            onClick={handleCopy}
            disabled={isStreaming || !text.trim()}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-md bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground",
              "hover:opacity-90 transition disabled:opacity-50 disabled:cursor-not-allowed",
            )}
          >
            <Copy className="h-3.5 w-3.5" />
            Kopyala
          </button>
        </footer>
      </div>
    </div>
  );
}
