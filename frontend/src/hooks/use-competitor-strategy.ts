"use client";

import { useCallback, useRef, useState } from "react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api/client";

export interface UseCompetitorStrategyReturn {
  text: string;
  isStreaming: boolean;
  fetch: () => void;
  reset: () => void;
}

export function useCompetitorStrategy(
  productId: number | null,
): UseCompetitorStrategyReturn {
  const [text, setText] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const reset = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    setText("");
    setIsStreaming(false);
  }, []);

  const fetch = useCallback(() => {
    if (productId === null) return;

    // Abort any in-flight stream before starting a new one
    if (abortRef.current) {
      abortRef.current.abort();
    }

    const controller = new AbortController();
    abortRef.current = controller;

    setText("");
    setIsStreaming(true);

    void (async () => {
      try {
        const stream = api.competitors.strategyStream(productId, {
          signal: controller.signal,
        });

        for await (const frame of stream) {
          if ("delta" in frame) {
            setText((prev) => prev + frame.delta);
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
  }, [productId]);

  return { text, isStreaming, fetch, reset };
}
