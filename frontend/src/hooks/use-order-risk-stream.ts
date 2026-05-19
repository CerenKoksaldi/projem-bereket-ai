"use client";

import { useCallback, useRef, useState } from "react";
import { api } from "@/lib/api/client";
import { handleSSEError } from "@/lib/sse-error";

export function useOrderRiskStream() {
  const [text, setText] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const reset = useCallback(() => {
    abortRef.current?.abort();
    setText("");
    setIsStreaming(false);
  }, []);

  const fetch = useCallback(async (orderId: number) => {
    abortRef.current?.abort();
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    setText("");
    setIsStreaming(true);

    try {
      const stream = api.orders.riskAnalysisStream(orderId, { signal: ctrl.signal });
      for await (const frame of stream) {
        if ("error" in frame) {
          handleSSEError(frame);
          break;
        }
        if ("delta" in frame) {
          setText((prev) => prev + frame.delta);
        }
        if ("done" in frame) break;
      }
    } catch (err: unknown) {
      if (err instanceof Error && err.name === "AbortError") return;
      setText((prev) => prev + "\n\nBağlantı hatası.");
    } finally {
      setIsStreaming(false);
    }
  }, []);

  return { text, isStreaming, fetch, reset };
}
