"use client";

import { useRouter, useSearchParams, usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { api, type OrderListParams } from "@/lib/api/client";
import { useActiveProfile } from "@/contexts/business-profile-context";
import { useUrlMemory } from "@/hooks/use-url-memory";
import { cn } from "@/lib/utils";
import { OrderStatusCards } from "@/components/features/orders/order-status-cards";
import {
  OrderFilterBar,
  type OrderFilters,
} from "@/components/features/orders/order-filter-bar";
import { OrderTable } from "@/components/features/orders/order-table";

const PAGE_SIZE = 20;

function toParams(f: OrderFilters, offset: number): OrderListParams {
  return {
    status: f.status || undefined,
    from_date: f.from_date || undefined,
    to_date: f.to_date || undefined,
    limit: PAGE_SIZE,
    offset,
  };
}

export function SiparisClient() {
  useUrlMemory("bereketai:url:siparis");
  const { activeProfileId } = useActiveProfile();
  const router = useRouter();
  const searchParams = useSearchParams();
  const pathname = usePathname();

  const status = searchParams.get("durum") ?? "";
  const from_date = searchParams.get("baslangic") ?? "";
  const to_date = searchParams.get("bitis") ?? "";
  const page = Number(searchParams.get("sayfa") ?? "1");
  const offset = (page - 1) * PAGE_SIZE;
  const filters: OrderFilters = { status, from_date, to_date };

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
    queryKey: ["orders", "list", params, activeProfileId],
    queryFn: () => api.orders.list(params),
    staleTime: 15_000,
  });

  function handleFilterChange(next: OrderFilters) {
    updateParams({ durum: next.status, baslangic: next.from_date, bitis: next.to_date, sayfa: "" });
  }

  const total = data?.total ?? 0;
  const showingFrom = total === 0 ? 0 : offset + 1;
  const showingTo = Math.min(offset + PAGE_SIZE, total);
  const canPrev = offset > 0;
  const canNext = offset + PAGE_SIZE < total;

  return (
    <div className="space-y-6">
      <OrderStatusCards />

      <OrderFilterBar value={filters} onChange={handleFilterChange} />

      {isError ? (
        <div
          role="alert"
          className="flex items-center justify-between rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm"
        >
          <span className="text-destructive">Siparişler yüklenemedi.</span>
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
          <OrderTable
            orders={data?.items ?? []}
            isLoading={isLoading}
            pageOffset={offset}
          />

          <div className="flex items-center justify-between text-sm text-muted-foreground">
            <span>
              {showingFrom}–{showingTo} / {total.toLocaleString("tr-TR")} sipariş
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
    </div>
  );
}
