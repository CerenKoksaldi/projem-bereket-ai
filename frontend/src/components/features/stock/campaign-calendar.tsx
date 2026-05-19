"use client";

import { Calendar, Sparkles } from "lucide-react";
import type { CampaignOccasion } from "@/lib/api/client";
import { cn } from "@/lib/utils";

interface Props {
  campaigns: CampaignOccasion[];
  isLoading: boolean;
  onSelect: (occasion: CampaignOccasion) => void;
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString("tr-TR", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  } catch {
    return iso;
  }
}

export function CampaignCalendar({ campaigns, isLoading, onSelect }: Props) {
  if (isLoading) {
    return (
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3 lg:grid-cols-5">
        {Array.from({ length: 5 }).map((_, i) => (
          <div key={i} aria-hidden className="h-32 animate-pulse rounded-xl border border-border bg-card" />
        ))}
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-3 lg:grid-cols-5">
      {campaigns.map((c) => {
        const urgent = c.days_until <= 30;
        return (
          <article
            key={c.name}
            className={cn(
              "flex flex-col gap-2 rounded-xl border border-border bg-card p-4",
              urgent && "border-primary/60 ring-1 ring-primary/40",
            )}
          >
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <Calendar className="h-3 w-3" />
              {formatDate(c.date)}
            </div>
            <h3 className="text-sm font-semibold leading-tight">{c.name}</h3>
            <p
              className={cn(
                "text-xs",
                urgent ? "font-medium text-primary" : "text-muted-foreground",
              )}
            >
              {c.days_until === 0
                ? "Bugün"
                : c.days_until === 1
                  ? "Yarın"
                  : `${c.days_until} gün sonra`}
            </p>
            <button
              type="button"
              onClick={() => onSelect(c)}
              className={cn(
                "mt-auto inline-flex items-center justify-center gap-1.5 rounded-md bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground",
                "hover:opacity-90 transition",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              )}
            >
              <Sparkles className="h-3.5 w-3.5" />
              İçerik Üret
            </button>
          </article>
        );
      })}
    </div>
  );
}
