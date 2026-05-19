"use client";

import { useCallback, useRef, useState } from "react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api/client";
import { handleSSEError } from "@/lib/sse-error";

export interface UsePricingActionReturn {
  text: string;
  isStreaming: boolean;
  fetch: (productId: number) => void;
  reset: () => void;
}

export function usePricingAction(): UsePricingActionReturn {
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

  const fetch = useCallback((productId: number) => {
    if (abortRef.current) {
      abortRef.current.abort();
    }

    const controller = new AbortController();
    abortRef.current = controller;

    setText("");
    setIsStreaming(true);

    void (async () => {
      try {
        const stream = api.finance.pricingActionStream(productId, {
          signal: controller.signal,
        });

        for await (const frame of stream) {
          if ("delta" in frame) {
            setText((prev) => prev + frame.delta);
          } else if ("done" in frame && frame.done) {
            break;
          } else if ("error" in frame) {
            handleSSEError(frame);
            break;
          }
        }
      } catch (err) {
        if (err instanceof Error && err.name === "AbortError") {
          return;
        }
        if (err instanceof ApiError) {
          toast.error("Fiyat analizi alınamadı. Lütfen tekrar deneyin.");
        } else {
          toast.error("Bağlantı sorunu. Fiyat analizi alınamadı.");
        }
      } finally {
        setIsStreaming(false);
      }
    })();
  }, []);

  return { text, isStreaming, fetch, reset };
}
