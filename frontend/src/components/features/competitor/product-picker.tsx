"use client";

import { useQuery } from "@tanstack/react-query";
import { api, ProductListItem } from "@/lib/api/client";
import { formatTRY } from "@/lib/utils";

export interface ProductPickerProps {
  selectedId: number | null;
  onSelect: (id: number) => void;
}

function groupByCategory(
  items: ProductListItem[],
): Record<string, ProductListItem[]> {
  return items.reduce<Record<string, ProductListItem[]>>((acc, item) => {
    const cat = item.category ?? "Diğer";
    if (!acc[cat]) acc[cat] = [];
    acc[cat].push(item);
    return acc;
  }, {});
}

export function ProductPicker({ selectedId, onSelect }: ProductPickerProps) {
  const { data, isPending } = useQuery({
    queryKey: ["products"],
    queryFn: () => api.products.list(),
    staleTime: 5 * 60 * 1000,
  });

  const grouped = data ? groupByCategory(data.items) : {};
  const categories = Object.keys(grouped).sort();

  return (
    <div className="flex flex-col gap-1.5">
      <label
        htmlFor="product-picker"
        className="text-sm font-medium text-foreground"
      >
        Karşılaştırılacak ürün
      </label>
      <select
        id="product-picker"
        aria-label="Karşılaştırılacak ürünü seçin"
        disabled={isPending}
        value={selectedId ?? ""}
        onChange={(e) => {
          const val = e.target.value;
          if (val) onSelect(Number(val));
        }}
        className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
      >
        <option value="" disabled>
          {isPending ? "Ürünler yükleniyor…" : "Ürün seçin…"}
        </option>
        {categories.map((cat) => (
          <optgroup key={cat} label={cat}>
            {grouped[cat].map((product) => (
              <option key={product.id} value={product.id}>
                {product.name} — {formatTRY(product.price_cents)}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    </div>
  );
}
