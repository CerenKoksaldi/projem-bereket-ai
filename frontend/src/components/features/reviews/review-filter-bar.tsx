"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { cn } from "@/lib/utils";

export interface ReviewFilters {
  product_id: string;
  sentiment: string;
  min_rating: string;
}

interface Props {
  value: ReviewFilters;
  onChange: (next: ReviewFilters) => void;
}

const SENTIMENT_OPTIONS = [
  { value: "", label: "Tüm duygular" },
  { value: "pozitif", label: "Pozitif" },
  { value: "negatif", label: "Negatif" },
  { value: "nötr", label: "Nötr" },
];

const RATING_OPTIONS = [
  { value: "", label: "Tüm puanlar" },
  { value: "5", label: "5★ ve üzeri" },
  { value: "4", label: "4★ ve üzeri" },
  { value: "3", label: "3★ ve üzeri" },
  { value: "2", label: "2★ ve üzeri" },
  { value: "1", label: "1★ ve üzeri" },
];

export function ReviewFilterBar({ value, onChange }: Props) {
  const { data: productsData } = useQuery({
    queryKey: ["products", "list-mini"],
    queryFn: () => api.products.list(),
    staleTime: 5 * 60_000,
  });

  const inputClasses = cn(
    "rounded-md border border-border bg-card px-3 py-2 text-sm",
    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
  );

  return (
    <div className="flex flex-wrap items-end gap-3 rounded-xl border border-border bg-card p-4">
      <div className="flex flex-col gap-1">
        <label htmlFor="product-filter" className="text-xs font-medium text-muted-foreground">
          Ürün
        </label>
        <select
          id="product-filter"
          value={value.product_id}
          onChange={(e) => onChange({ ...value, product_id: e.target.value })}
          className={inputClasses}
        >
          <option value="">Tüm ürünler</option>
          {productsData?.items.map((p) => (
            <option key={p.id} value={String(p.id)}>
              {p.name}
            </option>
          ))}
        </select>
      </div>

      <div className="flex flex-col gap-1">
        <label htmlFor="sentiment-filter" className="text-xs font-medium text-muted-foreground">
          Duygu
        </label>
        <select
          id="sentiment-filter"
          value={value.sentiment}
          onChange={(e) => onChange({ ...value, sentiment: e.target.value })}
          className={inputClasses}
        >
          {SENTIMENT_OPTIONS.map((s) => (
            <option key={s.value} value={s.value}>
              {s.label}
            </option>
          ))}
        </select>
      </div>

      <div className="flex flex-col gap-1">
        <label htmlFor="rating-filter" className="text-xs font-medium text-muted-foreground">
          Minimum Puan
        </label>
        <select
          id="rating-filter"
          value={value.min_rating}
          onChange={(e) => onChange({ ...value, min_rating: e.target.value })}
          className={inputClasses}
        >
          {RATING_OPTIONS.map((r) => (
            <option key={r.value} value={r.value}>
              {r.label}
            </option>
          ))}
        </select>
      </div>

      <button
        type="button"
        onClick={() => onChange({ product_id: "", sentiment: "", min_rating: "" })}
        className={cn(
          "rounded-md border border-border bg-muted/40 px-3 py-2 text-sm font-medium",
          "hover:bg-muted transition",
        )}
      >
        Sıfırla
      </button>
    </div>
  );
}
