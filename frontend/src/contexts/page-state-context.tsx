"use client";

import { createContext, useContext, useEffect, useRef, useState } from "react";
import type { ChatUiMessage } from "@/hooks/use-streaming-chat";
import { useActiveProfile } from "@/contexts/business-profile-context";

const CHAT_KEY = "bereketai:chat:v1";

type DashboardPeriod = "7d" | "30d" | "all";

interface PageStateStore {
  // Chat (Strateji Odası)
  chatMessages: ChatUiMessage[];
  setChatMessages: React.Dispatch<React.SetStateAction<ChatUiMessage[]>>;

  // Ana Panel
  dashboardPeriod: DashboardPeriod;
  setDashboardPeriod: React.Dispatch<React.SetStateAction<DashboardPeriod>>;
  dashboardInsight: string;
  setDashboardInsight: React.Dispatch<React.SetStateAction<string>>;

  // Rakip Radarı
  competitorSelectedId: number | null;
  setCompetitorSelectedId: React.Dispatch<React.SetStateAction<number | null>>;
  competitorStrategyByProduct: Record<number, string>;
  setCompetitorStrategyByProduct: React.Dispatch<
    React.SetStateAction<Record<number, string>>
  >;

  // Öngörü Merkezi
  forecastBrief: string;
  setForecastBrief: React.Dispatch<React.SetStateAction<string>>;
}

const PageStateContext = createContext<PageStateStore | null>(null);

export function PageStateProvider({ children }: { children: React.ReactNode }) {
  const { activeProfileId } = useActiveProfile();

  // Chat
  const [chatMessages, setChatMessages] = useState<ChatUiMessage[]>([]);

  // Dashboard
  const [dashboardPeriod, setDashboardPeriod] = useState<DashboardPeriod>("30d");
  const [dashboardInsight, setDashboardInsight] = useState("");

  // Competitor
  const [competitorSelectedId, setCompetitorSelectedId] = useState<number | null>(null);
  const [competitorStrategyByProduct, setCompetitorStrategyByProduct] = useState<
    Record<number, string>
  >({});

  // Forecast
  const [forecastBrief, setForecastBrief] = useState("");

  // Mount: chat sessionStorage'dan yükle (hydration-safe)
  useEffect(() => {
    try {
      const saved = sessionStorage.getItem(CHAT_KEY);
      if (saved) {
        const parsed = JSON.parse(saved) as ChatUiMessage[];
        if (Array.isArray(parsed) && parsed.length > 0) {
          setChatMessages(parsed);
        }
      }
    } catch {
      // erişilemez — sessizce yoksay
    }
  }, []);

  // chatMessages her değiştiğinde sessionStorage'a yaz
  useEffect(() => {
    try {
      if (chatMessages.length === 0) {
        sessionStorage.removeItem(CHAT_KEY);
      } else {
        sessionStorage.setItem(CHAT_KEY, JSON.stringify(chatMessages));
      }
    } catch {
      // quota / private mode
    }
  }, [chatMessages]);

  // Profil değiştiğinde profile-bağlı state'leri sıfırla
  const lastProfileIdRef = useRef(activeProfileId);
  useEffect(() => {
    if (activeProfileId === lastProfileIdRef.current) return;
    lastProfileIdRef.current = activeProfileId;
    setDashboardInsight("");
    setCompetitorSelectedId(null);
    setCompetitorStrategyByProduct({});
    setForecastBrief("");
    // dashboardPeriod ve chatMessages korunur (kullanıcı tercihi / sohbet geçmişi)
  }, [activeProfileId]);

  return (
    <PageStateContext.Provider
      value={{
        chatMessages,
        setChatMessages,
        dashboardPeriod,
        setDashboardPeriod,
        dashboardInsight,
        setDashboardInsight,
        competitorSelectedId,
        setCompetitorSelectedId,
        competitorStrategyByProduct,
        setCompetitorStrategyByProduct,
        forecastBrief,
        setForecastBrief,
      }}
    >
      {children}
    </PageStateContext.Provider>
  );
}

export function usePageState(): PageStateStore {
  const ctx = useContext(PageStateContext);
  if (!ctx) throw new Error("usePageState must be used within PageStateProvider");
  return ctx;
}
