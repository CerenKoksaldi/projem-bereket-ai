"use client";

import { useCallback, useRef, useState } from "react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api/client";
import { handleSSEError } from "@/lib/sse-error";
import { usePageState } from "@/contexts/page-state-context";

export interface UseForecastBriefReturn {
  text: string;
  isStreaming: boolean;
  fetch: () => Promise<void>;
  reset: () => void;
}

export function useForecastBrief(): UseForecastBriefReturn {
  const { forecastBrief: text, setForecastBrief: setText } = usePageState();
  const [isStreaming, setIsStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const reset = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    setText("");
    setIsStreaming(false);
  }, [setText]);

  const fetch = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setText("");
    setIsStreaming(true);

    try {
      const stream = api.forecast.briefStream({ signal: controller.signal });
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
      if (err instanceof Error && err.name === "AbortError") return;
      if (err instanceof ApiError) {
        toast.error("Öngörü özeti alınamadı.");
      } else {
        toast.error("Bağlantı sorunu.");
      }
    } finally {
      setIsStreaming(false);
    }
  }, [setText]);

  return { text, isStreaming, fetch, reset };
}
