"use client";

import { InfoTooltip } from "@/components/ui/info-tooltip";
import { cn } from "@/lib/utils";

export type ProductSort = "name" | "stock_asc" | "stock_desc" | "rating_desc" | "price_asc" | "price_desc";

export interface ProductFilters {
  category: string;
  bestseller_only: boolean;
  active_only: boolean;
  sort: ProductSort;
  search: string;
}

interface Props {
  categories: string[];
  value: ProductFilters;
  onChange: (next: ProductFilters) => void;
}

const SORT_OPTIONS: { value: ProductSort; label: string }[] = [
  { value: "name", label: "İsme göre" },
  { value: "stock_asc", label: "Stok ↑" },
  { value: "stock_desc", label: "Stok ↓" },
  { value: "rating_desc", label: "Puan ↓" },
  { value: "price_asc", label: "Fiyat ↑" },
  { value: "price_desc", label: "Fiyat ↓" },
];

export function ProductFilterBar({ categories, value, onChange }: Props) {
  const inputClasses = cn(
    "rounded-md border border-border bg-card px-3 py-2 text-sm",
    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
  );

  return (
    <div className="flex flex-wrap items-end gap-3 rounded-xl border border-border bg-card p-4">
      <div className="flex flex-col gap-1 min-w-[200px] flex-1">
        <label htmlFor="product-search" className="text-xs font-medium text-muted-foreground">
          Ara
        </label>
        <input
          id="product-search"
          type="search"
          placeholder="Ürün adı…"
          value={value.search}
          onChange={(e) => onChange({ ...value, search: e.target.value })}
          className={inputClasses}
        />
      </div>

      <div className="flex flex-col gap-1">
        <label htmlFor="category-filter" className="text-xs font-medium text-muted-foreground">
          Kategori
        </label>
        <select
          id="category-filter"
          value={value.category}
          onChange={(e) => onChange({ ...value, category: e.target.value })}
          className={inputClasses}
        >
          <option value="">Tüm kategoriler</option>
          {categories.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </div>

      <div className="flex flex-col gap-1">
        <label htmlFor="sort-filter" className="text-xs font-medium text-muted-foreground">
          Sırala
        </label>
        <select
          id="sort-filter"
          value={value.sort}
          onChange={(e) => onChange({ ...value, sort: e.target.value as ProductSort })}
          className={inputClasses}
        >
          {SORT_OPTIONS.map((s) => (
            <option key={s.value} value={s.value}>
              {s.label}
            </option>
          ))}
        </select>
      </div>

      <label className="flex items-center gap-2 px-2 py-2 text-sm">
        <input
          type="checkbox"
          checked={value.bestseller_only}
          onChange={(e) => onChange({ ...value, bestseller_only: e.target.checked })}
          className="h-4 w-4 rounded border-border"
        />
        Sadece çok satanlar
      </label>

      <label className="flex items-center gap-2 px-2 py-2 text-sm">
        <input
          type="checkbox"
          checked={value.active_only}
          onChange={(e) => onChange({ ...value, active_only: e.target.checked })}
          className="h-4 w-4 rounded border-border"
        />
        Sadece aktif
        <InfoTooltip
          ariaLabel="Aktif ürün açıklaması"
          content="Şu an pazaryerlerinde satışta olan ve stokta bulunan ürünler."
        />
      </label>
    </div>
  );
}
