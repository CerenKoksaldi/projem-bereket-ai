"use client";

import { useState, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, XCircle, Sparkles } from "lucide-react";
import { api, type ProductRead } from "@/lib/api/client";
import { useActiveProfile } from "@/contexts/business-profile-context";
import { ProductFilterBar, type ProductFilters } from "@/components/features/products/product-filter-bar";
import { ProductDetailDrawer } from "@/components/features/products/product-detail-drawer";
import { cn, formatTRY } from "@/lib/utils";

// ─── Default filter state ─────────────────────────────────────────────────────

const DEFAULT_FILTERS: ProductFilters = {
  category: "",
  bestseller_only: false,
  active_only: false,
  sort: "name",
  search: "",
};

// ─── Client-side filter + sort ────────────────────────────────────────────────

function applyFilters(items: ProductRead[], filters: ProductFilters): ProductRead[] {
  let result = items;

  if (filters.category !== "") {
    result = result.filter((p) => p.category === filters.category);
  }

  if (filters.bestseller_only) {
    result = result.filter((p) => p.is_bestseller === true);
  }

  if (filters.active_only) {
    result = result.filter((p) => p.is_active === true);
  }

  if (filters.search.trim() !== "") {
    const needle = filters.search.trim().toLowerCase();
    result = result.filter((p) => p.name.toLowerCase().includes(needle));
  }

  result = [...result].sort((a, b) => {
    switch (filters.sort) {
      case "name":
        return a.name.localeCompare(b.name, "tr-TR", { numeric: true });
      case "stock_asc":
        return a.stock_quantity - b.stock_quantity;
      case "stock_desc":
        return b.stock_quantity - a.stock_quantity;
      case "rating_desc": {
        const ra = a.rating_avg ?? -Infinity;
        const rb = b.rating_avg ?? -Infinity;
        return rb - ra;
      }
      case "price_asc":
        return a.price_cents - b.price_cents;
      case "price_desc":
        return b.price_cents - a.price_cents;
      default:
        return 0;
    }
  });

  return result;
}

// ─── Stock badge ──────────────────────────────────────────────────────────────

function StockCell({ qty }: { qty: number }) {
  if (qty < 10) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-medium text-red-800 dark:bg-red-950 dark:text-red-200">
        <AlertTriangle className="h-3 w-3" aria-hidden />
        {qty} adet · Kritik
      </span>
    );
  }
  if (qty < 30) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-800 dark:bg-amber-950 dark:text-amber-200">
        <AlertTriangle className="h-3 w-3" aria-hidden />
        {qty} adet
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-medium text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
      <CheckCircle2 className="h-3 w-3" aria-hidden />
      {qty} adet
    </span>
  );
}

// ─── Table skeleton ───────────────────────────────────────────────────────────

function TableSkeleton() {
  return (
    <div className="overflow-hidden rounded-xl border border-border">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border bg-muted/50">
            <th className="px-4 py-3 text-left font-medium text-muted-foreground">Ürün</th>
            <th className="px-4 py-3 text-left font-medium text-muted-foreground">Kategori</th>
            <th className="px-4 py-3 text-right font-medium text-muted-foreground">Fiyat</th>
            <th className="px-4 py-3 text-left font-medium text-muted-foreground">Stok</th>
            <th className="px-4 py-3 text-left font-medium text-muted-foreground">Durum</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border bg-card">
          {Array.from({ length: 8 }).map((_, i) => (
            <tr key={i} className="animate-pulse">
              <td className="px-4 py-4">
                <div className="flex items-center gap-3">
                  <div className="h-9 w-9 shrink-0 rounded-lg bg-muted" />
                  <div className="h-4 w-40 rounded bg-muted" />
                </div>
              </td>
              <td className="px-4 py-4"><div className="h-4 w-24 rounded bg-muted" /></td>
              <td className="px-4 py-4 text-right"><div className="ml-auto h-4 w-20 rounded bg-muted" /></td>
              <td className="px-4 py-4"><div className="h-5 w-24 rounded-full bg-muted" /></td>
              <td className="px-4 py-4"><div className="h-5 w-14 rounded-full bg-muted" /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ─── Product Table ────────────────────────────────────────────────────────────

interface TableProps {
  products: ProductRead[];
  onSelect: (p: ProductRead) => void;
}

function ProductTable({ products, onSelect }: TableProps) {
  if (products.length === 0) {
    return (
      <div className="rounded-xl border border-border bg-card p-12 text-center text-sm text-muted-foreground">
        Bu filtreyle eşleşen ürün bulunamadı.
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-border">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border bg-muted/50">
            <th className="px-4 py-3 text-left font-medium text-muted-foreground">Ürün</th>
            <th className="px-4 py-3 text-left font-medium text-muted-foreground">Kategori</th>
            <th className="px-4 py-3 text-right font-medium text-muted-foreground">Fiyat</th>
            <th className="px-4 py-3 text-left font-medium text-muted-foreground">Stok</th>
            <th className="px-4 py-3 text-left font-medium text-muted-foreground">Durum</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border bg-card">
          {products.map((p) => {
            const initials = p.name.slice(0, 2).toUpperCase();
            return (
              <tr
                key={p.id}
                onClick={() => onSelect(p)}
                className="cursor-pointer transition-colors hover:bg-muted/40 focus-within:bg-muted/40"
              >
                {/* Ürün */}
                <td className="px-4 py-4">
                  <div className="flex items-center gap-3">
                    <div
                      aria-hidden
                      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-[11px] font-bold text-primary"
                    >
                      {initials}
                    </div>
                    <div className="min-w-0">
                      <p className="truncate font-medium leading-snug" title={p.name}>
                        {p.name}
                      </p>
                      {p.is_bestseller && (
                        <span className="inline-flex items-center gap-0.5 text-[10px] font-semibold text-primary">
                          <Sparkles className="h-2.5 w-2.5" aria-hidden />
                          Çok Satan
                        </span>
                      )}
                    </div>
                  </div>
                </td>

                {/* Kategori */}
                <td className="px-4 py-4">
                  <span className="rounded-md bg-muted px-2 py-0.5 text-xs font-medium text-muted-foreground">
                    {p.category}
                  </span>
                </td>

                {/* Fiyat */}
                <td className="px-4 py-4 text-right font-semibold tabular-nums">
                  {formatTRY(p.price_cents)}
                </td>

                {/* Stok */}
                <td className="px-4 py-4">
                  <StockCell qty={p.stock_quantity} />
                </td>

                {/* Durum */}
                <td className="px-4 py-4">
                  {p.is_active ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-green-100 px-2.5 py-0.5 text-xs font-medium text-green-800 dark:bg-green-950 dark:text-green-200">
                      <CheckCircle2 className="h-3 w-3" aria-hidden />
                      Aktif
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full bg-zinc-100 px-2.5 py-0.5 text-xs font-medium text-zinc-500 dark:bg-zinc-800 dark:text-zinc-400">
                      <XCircle className="h-3 w-3" aria-hidden />
                      Pasif
                    </span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function UrunlerPage() {
  const { activeProfileId } = useActiveProfile();

  const [filters, setFilters] = useState<ProductFilters>(DEFAULT_FILTERS);
  const [selected, setSelected] = useState<ProductRead | null>(null);

  const {
    data: productPage,
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: ["products", "full", activeProfileId],
    queryFn: () => api.products.listFull({ limit: 500 }),
    staleTime: 60_000,
  });

  const { data: categoryDefs } = useQuery({
    queryKey: ["categories", activeProfileId],
    queryFn: () => api.categories.list(),
    staleTime: 5 * 60_000,
  });

  const categories = useMemo<string[]>(() => {
    if (categoryDefs && categoryDefs.length > 0) {
      return categoryDefs.map((c) => c.name).sort((a, b) =>
        a.localeCompare(b, "tr-TR", { numeric: true }),
      );
    }
    if (!productPage) return [];
    const unique = Array.from(new Set(productPage.items.map((p) => p.category)));
    return unique.sort((a, b) => a.localeCompare(b, "tr-TR", { numeric: true }));
  }, [categoryDefs, productPage]);

  const filteredProducts = useMemo<ProductRead[]>(() => {
    if (!productPage) return [];
    return applyFilters(productPage.items, filters);
  }, [productPage, filters]);

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">Ürün Yönetimi</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Ürün portföyünü görüntüle, fiyat ve stok bilgilerini güncelle.
        </p>
      </header>

      <ProductFilterBar
        categories={categories}
        value={filters}
        onChange={setFilters}
      />

      {!isLoading && !isError && (
        <p className="text-xs text-muted-foreground" aria-live="polite">
          {filteredProducts.length} ürün listeleniyor
          {productPage && filteredProducts.length !== productPage.items.length
            ? ` (toplam ${productPage.items.length})`
            : ""}
        </p>
      )}

      {isError && (
        <div
          role="alert"
          className="flex flex-col items-center gap-3 rounded-xl border border-destructive/40 bg-destructive/5 p-8 text-center"
        >
          <p className="text-sm font-medium text-destructive">
            Ürünler yüklenirken bir hata oluştu.
          </p>
          <p className="text-xs text-muted-foreground">
            {error instanceof Error ? error.message : "Bilinmeyen hata"}
          </p>
          <button
            type="button"
            onClick={() => void refetch()}
            className={cn(
              "rounded-md border border-border px-3 py-1.5 text-xs font-medium",
              "hover:bg-muted transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            )}
          >
            Yeniden dene
          </button>
        </div>
      )}

      {!isError && (
        isLoading
          ? <TableSkeleton />
          : <ProductTable products={filteredProducts} onSelect={setSelected} />
      )}

      <ProductDetailDrawer
        product={selected}
        onClose={() => setSelected(null)}
      />
    </div>
  );
}
