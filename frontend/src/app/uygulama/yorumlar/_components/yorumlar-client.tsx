"use client";

import { useState } from "react";
import { useRouter, useSearchParams, usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { api, type ReviewListParams, type ReviewRead } from "@/lib/api/client";
import { useActiveProfile } from "@/contexts/business-profile-context";
import { useUrlMemory } from "@/hooks/use-url-memory";
import { cn } from "@/lib/utils";
import { ReviewSummaryCards } from "@/components/features/reviews/review-summary-cards";
import { ReviewRatingDistributionChart } from "@/components/features/reviews/review-rating-distribution-chart";
import {
  ReviewFilterBar,
  type ReviewFilters,
} from "@/components/features/reviews/review-filter-bar";
import { ReviewList } from "@/components/features/reviews/review-list";
import { ReviewReplyModal } from "@/components/features/reviews/review-reply-modal";
import { PackagingComplaintsCard } from "@/components/features/reviews/packaging-complaints-card";

const PAGE_SIZE = 12;

function toParams(f: ReviewFilters, offset: number): ReviewListParams {
  return {
    product_id: f.product_id ? Number(f.product_id) : undefined,
    sentiment: f.sentiment || undefined,
    min_rating: f.min_rating ? Number(f.min_rating) : undefined,
    limit: PAGE_SIZE,
    offset,
  };
}

export function YorumlarClient() {
  useUrlMemory("bereketai:url:yorumlar");
  const { activeProfileId } = useActiveProfile();
  const router = useRouter();
  const searchParams = useSearchParams();
  const pathname = usePathname();
  const [replyTarget, setReplyTarget] = useState<ReviewRead | null>(null);

  const product_id = searchParams.get("urun") ?? "";
  const sentiment = searchParams.get("duygu") ?? "";
  const min_rating = searchParams.get("puan") ?? "";
  const page = Number(searchParams.get("sayfa") ?? "1");
  const offset = (page - 1) * PAGE_SIZE;
  const filters: ReviewFilters = { product_id, sentiment, min_rating };

  function updateParams(updates: Record<string, string>) {
    const params = new URLSearchParams(searchParams.toString());
    for (const [key, value] of Object.entries(updates)) {
      if (value) {
        params.set(key, value);
      } else {
        params.delete(key);
      }
    }
    router.replace(`${pathname}?${params.toString()}`, { scroll: false });
  }

  const params = toParams(filters, offset);
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["reviews", "list", params, activeProfileId],
    queryFn: () => api.reviews.list(params),
    staleTime: 15_000,
  });

  const { data: summaryData } = useQuery({
    queryKey: ["reviews", "summary", activeProfileId],
    queryFn: () => api.reviews.summary(),
    staleTime: 60_000,
  });

  function handleFilterChange(next: ReviewFilters) {
    updateParams({ urun: next.product_id, duygu: next.sentiment, puan: next.min_rating, sayfa: "" });
  }

  const total = data?.total ?? 0;
  const showingFrom = total === 0 ? 0 : offset + 1;
  const showingTo = Math.min(offset + PAGE_SIZE, total);
  const canPrev = offset > 0;
  const canNext = offset + PAGE_SIZE < total;

  return (
    <div className="space-y-6">
      <ReviewSummaryCards />

      <div className="grid gap-6 lg:grid-cols-[1fr_2fr]">
        <ReviewRatingDistributionChart />
        <ReviewFilterBar value={filters} onChange={handleFilterChange} />
      </div>

      <PackagingComplaintsCard summary={summaryData} />

      {isError ? (
        <div
          role="alert"
          className="flex items-center justify-between rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm"
        >
          <span className="text-destructive">Yorumlar yüklenemedi.</span>
          <button
            type="button"
            onClick={() => void refetch()}
            className={cn(
              "rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium",
              "hover:bg-muted transition",
            )}
          >
            Tekrar dene
          </button>
        </div>
      ) : (
        <>
          <ReviewList
            reviews={data?.items ?? []}
            isLoading={isLoading}
            onReply={setReplyTarget}
          />

          <div className="flex items-center justify-between text-sm text-muted-foreground">
            <span>
              {showingFrom}–{showingTo} / {total.toLocaleString("tr-TR")} yorum
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => updateParams({ sayfa: page > 2 ? String(page - 1) : "" })}
                disabled={!canPrev}
                className={cn(
                  "inline-flex items-center gap-1 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium",
                  "hover:bg-muted transition disabled:cursor-not-allowed disabled:opacity-50",
                )}
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Önceki
              </button>
              <button
                type="button"
                onClick={() => updateParams({ sayfa: String(page + 1) })}
                disabled={!canNext}
                className={cn(
                  "inline-flex items-center gap-1 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium",
                  "hover:bg-muted transition disabled:cursor-not-allowed disabled:opacity-50",
                )}
              >
                Sonraki
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </>
      )}

      <ReviewReplyModal review={replyTarget} onClose={() => setReplyTarget(null)} />
    </div>
  );
}
