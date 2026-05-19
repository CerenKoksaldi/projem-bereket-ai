"use client";

import { useCallback, useRef, useState } from "react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api/client";
import { usePageState } from "@/contexts/page-state-context";

export interface UseCompetitorStrategyReturn {
  text: string;
  isStreaming: boolean;
  fetch: () => void;
  reset: () => void;
}

export function useCompetitorStrategy(
  productId: number | null,
): UseCompetitorStrategyReturn {
  const { competitorStrategyByProduct, setCompetitorStrategyByProduct } = usePageState();
  const [isStreaming, setIsStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const text =
    productId !== null ? competitorStrategyByProduct[productId] ?? "" : "";

  const setTextForProduct = useCallback(
    (updater: (prev: string) => string) => {
      if (productId === null) return;
      setCompetitorStrategyByProduct((prev) => ({
        ...prev,
        [productId]: updater(prev[productId] ?? ""),
      }));
    },
    [productId, setCompetitorStrategyByProduct],
  );

  const reset = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    if (productId !== null) {
      setCompetitorStrategyByProduct((prev) => {
        const next = { ...prev };
        delete next[productId];
        return next;
      });
    }
    setIsStreaming(false);
  }, [productId, setCompetitorStrategyByProduct]);

  const fetch = useCallback(() => {
    if (productId === null) return;

    // Abort any in-flight stream before starting a new one
    if (abortRef.current) {
      abortRef.current.abort();
    }

    const controller = new AbortController();
    abortRef.current = controller;

    setTextForProduct(() => "");
    setIsStreaming(true);

    void (async () => {
      try {
        const stream = api.competitors.strategyStream(productId, {
          signal: controller.signal,
        });

        for await (const frame of stream) {
          if ("delta" in frame) {
            setTextForProduct((prev) => prev + frame.delta);
          } else if ("done" in frame && frame.done) {
            break;
          } else if ("error" in frame) {
            toast.error(`Strateji hatası: ${frame.error}`);
            break;
          }
        }
      } catch (err) {
        if (err instanceof Error && err.name === "AbortError") {
          return;
        }
        if (err instanceof ApiError) {
          toast.error("Strateji alınamadı. Lütfen tekrar deneyin.");
        } else {
          toast.error("Bağlantı sorunu. Strateji alınamadı.");
        }
      } finally {
        setIsStreaming(false);
      }
    })();
  }, [productId, setTextForProduct]);

  return { text, isStreaming, fetch, reset };
}
