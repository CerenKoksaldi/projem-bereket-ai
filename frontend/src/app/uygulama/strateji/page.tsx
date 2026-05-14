import type { Metadata } from "next";
import { ChatPanel } from "./_components/chat-panel";
import { AnalyticsPanel } from "@/components/features/analytics/analytics-panel";

export const metadata: Metadata = {
  title: "Strateji Odası",
  description: "Sanal CEO ile sohbet — işletme verini bilen Groq Llama destekli asistan.",
};

export default function StratejiOdasiPage() {
  return (
    <div className="flex h-[calc(100vh-8rem)] flex-col gap-4">
      <header className="shrink-0">
        <h1 className="text-3xl font-semibold tracking-tight">Strateji Odası</h1>
        <p className="text-muted-foreground">
          Sanal CEO ile sohbet — işletme verini bilen asistan.
        </p>
      </header>

      {/* Body: chat on the left, analytics panel on the right */}
      <div className="flex min-h-0 flex-1 gap-4">
        {/* Chat takes all remaining space */}
        <div className="min-h-0 flex-1">
          <ChatPanel />
        </div>

        {/* Analytics sidebar — hidden on small screens, visible from lg up */}
        <div className="hidden lg:flex">
          <AnalyticsPanel />
        </div>
      </div>
    </div>
  );
}
