"use client";

import { Star, MessageSquareQuote } from "lucide-react";
import type { ReviewRead } from "@/lib/api/client";
import { cn } from "@/lib/utils";
import { ComplaintCategoryBadge } from "./complaint-category-badge";

interface Props {
  reviews: ReviewRead[];
  isLoading: boolean;
  onReply: (review: ReviewRead) => void;
}

const SENTIMENT_STYLES: Record<string, string> = {
  pozitif: "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200",
  positive: "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200",
  negatif: "bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-200",
  negative: "bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-200",
  nötr: "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200",
  notr: "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200",
  neutral: "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200",
};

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

function Stars({ rating }: { rating: number }) {
  return (
    <div className="inline-flex" aria-label={`${rating} yıldız`}>
      {Array.from({ length: 5 }).map((_, i) => (
        <Star
          key={i}
          className={cn(
            "h-3.5 w-3.5",
            i < rating ? "fill-amber-400 text-amber-400" : "text-muted-foreground/40",
          )}
        />
      ))}
    </div>
  );
}

export function ReviewList({ reviews, isLoading, onReply }: Props) {
  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <div
            key={i}
            aria-hidden
            className="h-32 animate-pulse rounded-xl border border-border bg-card"
          />
        ))}
      </div>
    );
  }

  if (reviews.length === 0) {
    return (
      <div className="rounded-xl border border-border bg-card p-12 text-center text-sm text-muted-foreground">
        Bu filtreyle yorum bulunamadı.
      </div>
    );
  }

  return (
    <ul className="space-y-3">
      {reviews.map((r) => {
        const sentimentStyle =
          SENTIMENT_STYLES[r.sentiment.toLowerCase()] ??
          "bg-muted text-muted-foreground";
        return (
          <li
            key={r.id}
            className="rounded-xl border border-border bg-card p-4 transition hover:shadow-sm"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="flex flex-col">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold">{r.customer_name}</span>
                  {r.verified_purchase && (
                    <span className="rounded-full bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700">
                      Doğrulanmış
                    </span>
                  )}
                </div>
                <span className="text-xs text-muted-foreground">{formatDate(r.date)}</span>
              </div>
              <div className="flex flex-col items-end gap-1">
                <Stars rating={r.rating} />
                <div className="flex flex-wrap items-center justify-end gap-1">
                  <span
                    className={cn(
                      "inline-flex rounded-full px-2 py-0.5 text-[10px] font-medium",
                      sentimentStyle,
                    )}
                  >
                    {r.sentiment}
                  </span>
                  <ComplaintCategoryBadge category={r.complaint_category} />
                </div>
              </div>
            </div>
            {r.title && (
              <p className="mt-2 text-sm font-medium">{r.title}</p>
            )}
            <p className="mt-1 text-sm leading-relaxed text-foreground/80">{r.body}</p>
            {r.reply_from_seller && (
              <div className="mt-3 rounded-lg border border-border bg-muted/40 p-3">
                <span className="text-xs font-semibold text-muted-foreground">
                  Mağaza cevabı
                </span>
                <p className="mt-1 text-xs leading-relaxed">{r.reply_from_seller}</p>
              </div>
            )}
            <div className="mt-3 flex items-center justify-between">
              <span className="text-xs text-muted-foreground">
                {r.helpful_votes > 0 ? `${r.helpful_votes} kişi faydalı buldu` : ""}
              </span>
              <button
                type="button"
                onClick={() => onReply(r)}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium",
                  "hover:bg-muted hover:border-primary transition",
                  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                )}
              >
                <MessageSquareQuote className="h-3.5 w-3.5" />
                AI ile Cevap Yaz
              </button>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
