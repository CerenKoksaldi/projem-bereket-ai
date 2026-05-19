"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Package, Truck, Star, TriangleAlert, Loader2 } from "lucide-react";
import { api, type ReviewSummary } from "@/lib/api/client";
import { cn } from "@/lib/utils";

interface Props {
  summary: ReviewSummary | undefined;
}

export function PackagingComplaintsCard({ summary }: Props) {
  const queryClient = useQueryClient();

  const { mutateAsync: classifyAll, isPending } = useMutation({
    mutationFn: () => api.reviews.classifyAll(),
    onSuccess: (data) => {
      toast.success(`${data.classified_count} yorum sınıflandırıldı`);
      void queryClient.invalidateQueries({ queryKey: ["reviews"] });
    },
    onError: () => {
      toast.error("Sınıflandırma başarısız oldu. Tekrar deneyin.");
    },
  });

  const packagingCount = summary?.packaging_complaint_count ?? 0;
  const logisticsCount = summary?.logistics_complaint_count ?? 0;
  const adjustedRating = summary?.adjusted_rating_avg;
  const avgRating = summary?.avg_rating;

  const ratingDiffers =
    adjustedRating !== undefined &&
    avgRating !== undefined &&
    Math.abs(adjustedRating - avgRating) >= 0.05;

  return (
    <article className="rounded-xl border border-border bg-card p-5 space-y-4">
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <h2 className="text-sm font-semibold">Şikayet Analizi</h2>
        <button
          type="button"
          disabled={isPending}
          onClick={() => void classifyAll()}
          aria-label="Tum yorumlari AI ile siniflandir"
          className={cn(
            "inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium",
            "hover:bg-muted hover:border-primary transition",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            "disabled:cursor-not-allowed disabled:opacity-50",
          )}
        >
          {isPending ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />
          ) : null}
          Yorumları Sınıflandır
        </button>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="flex items-center gap-3 rounded-lg border border-border bg-amber-50/50 p-3 dark:bg-amber-950/20">
          <Package className="h-5 w-5 shrink-0 text-amber-600" aria-hidden />
          <div className="min-w-0">
            <p className="text-[10px] font-medium text-muted-foreground uppercase tracking-wide">
              Paketleme Şikayetleri
            </p>
            <p className="text-xl font-bold text-amber-700 dark:text-amber-400">
              {packagingCount}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3 rounded-lg border border-border bg-blue-50/50 p-3 dark:bg-blue-950/20">
          <Truck className="h-5 w-5 shrink-0 text-blue-600" aria-hidden />
          <div className="min-w-0">
            <p className="text-[10px] font-medium text-muted-foreground uppercase tracking-wide">
              Lojistik Şikayetleri
            </p>
            <p className="text-xl font-bold text-blue-700 dark:text-blue-400">
              {logisticsCount}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3 rounded-lg border border-border bg-card p-3">
          <Star className="h-5 w-5 shrink-0 text-amber-400 fill-amber-400" aria-hidden />
          <div className="min-w-0">
            <p className="text-[10px] font-medium text-muted-foreground uppercase tracking-wide">
              Ürün Puanı (lojistik hariç)
            </p>
            {adjustedRating !== undefined ? (
              <p
                className={cn(
                  "text-xl font-bold",
                  ratingDiffers ? "text-red-600 dark:text-red-400" : "text-foreground",
                )}
                aria-label={`Lojistik hariç ürün puanı ${adjustedRating.toFixed(1)}`}
              >
                {adjustedRating.toFixed(1)}{" "}
                <span
                  className="text-xs font-normal text-muted-foreground"
                  aria-hidden
                >
                  {ratingDiffers && avgRating !== undefined
                    ? `(genel: ${avgRating.toFixed(1)})`
                    : ""}
                </span>
              </p>
            ) : (
              <p className="text-xl font-bold text-muted-foreground">—</p>
            )}
          </div>
        </div>
      </div>

      {packagingCount > 0 && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2.5 text-xs text-amber-900 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200"
        >
          <TriangleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
          <span>
            Paketleme hasarı rapor edildi — üretim/nakliye sürecini gözden geçirin.
          </span>
        </div>
      )}
    </article>
  );
}
