"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api/client";

export interface UseDashboardSummaryReturn {
  text: string;
  isStreaming: boolean;
  retry: () => void;
}

export function useDashboardSummary(period: string): UseDashboardSummaryReturn {
  const [text, setText] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  // Use a ref to track the current abort controller so we can cancel on period change
  const abortRef = useRef<AbortController | null>(null);
  // Revision counter: incrementing this triggers a retry by re-running the effect
  const [revision, setRevision] = useState(0);

  const retry = useCallback(() => {
    setRevision((r) => r + 1);
  }, []);

  useEffect(() => {
    // Cancel any in-flight stream
    if (abortRef.current) {
      abortRef.current.abort();
    }

    const controller = new AbortController();
    abortRef.current = controller;

    setText("");
    setIsStreaming(true);

    void (async () => {
      try {
        const stream = api.dashboard.summaryStream(period, {
          signal: controller.signal,
        });

        for await (const frame of stream) {
          if ("delta" in frame) {
            setText((prev) => prev + frame.delta);
          } else if ("done" in frame && frame.done) {
            // Stream finished cleanly
            break;
          } else if ("error" in frame) {
            const msg = frame.error;
            toast.error(`Analiz hatası: ${msg}`);
            break;
          }
        }
      } catch (err) {
        // Ignore AbortError — it's an intentional cancel (period changed or retry)
        if (err instanceof Error && err.name === "AbortError") {
          return;
        }
        if (err instanceof ApiError) {
          toast.error("Anlık analiz yüklenemedi. Lütfen tekrar deneyin.");
        } else {
          toast.error("Bağlantı sorunu. Anlık analiz alınamadı.");
        }
      } finally {
        setIsStreaming(false);
      }
    })();

    return () => {
      controller.abort();
    };
    // revision is intentionally included so retry() re-triggers the effect
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [period, revision]);

  return { text, isStreaming, retry };
}
