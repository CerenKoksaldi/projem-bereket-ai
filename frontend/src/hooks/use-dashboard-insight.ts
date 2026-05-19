"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api/client";
import { useActiveProfile } from "@/contexts/business-profile-context";
import { usePageState } from "@/contexts/page-state-context";

export interface UseDashboardInsightReturn {
  text: string;
  isStreaming: boolean;
  retry: () => void;
}

export function useDashboardInsight(): UseDashboardInsightReturn {
  const { activeProfileId } = useActiveProfile();
  const { dashboardInsight: text, setDashboardInsight: setText } = usePageState();
  const [isStreaming, setIsStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const [revision, setRevision] = useState(0);

  const retry = useCallback(() => {
    setText("");
    setRevision((r) => r + 1);
  }, [setText]);

  useEffect(() => {
    // Context'te zaten metin varsa stream başlatma (navigasyondan dönüş)
    if (text.length > 0) return;

    if (abortRef.current) {
      abortRef.current.abort();
    }

    const controller = new AbortController();
    abortRef.current = controller;

    setIsStreaming(true);

    void (async () => {
      try {
        const stream = api.dashboard.insightStream({
          signal: controller.signal,
        });

        for await (const frame of stream) {
          if ("delta" in frame) {
            setText((prev) => prev + frame.delta);
          } else if ("done" in frame && frame.done) {
            break;
          } else if ("error" in frame) {
            toast.error(`Çıkarım hatası: ${frame.error}`);
            break;
          }
        }
      } catch (err) {
        if (err instanceof Error && err.name === "AbortError") return;
        if (err instanceof ApiError) {
          toast.error("Stratejik çıkarım yüklenemedi. Lütfen tekrar deneyin.");
        } else {
          toast.error("Bağlantı sorunu. Stratejik çıkarım alınamadı.");
        }
      } finally {
        setIsStreaming(false);
      }
    })();

    return () => {
      controller.abort();
    };
    // revision triggers retry; activeProfileId triggers a refresh when the
    // user switches business profiles (context already cleared by provider).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [revision, activeProfileId]);

  return { text, isStreaming, retry };
}
