"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Package,
  ShoppingCart,
  Boxes,
  Undo2,
  Star,
  Radar,
  type LucideIcon,
} from "lucide-react";
import { api, type DashboardCounts } from "@/lib/api/client";
import { cn, formatNumber } from "@/lib/utils";

// ─── Tile metadata ────────────────────────────────────────────────────────────

type TileKey = keyof DashboardCounts;

interface TileMeta {
  key: TileKey;
  label: string;
  Icon: LucideIcon;
}

const TILES: TileMeta[] = [
  { key: "products", label: "Ürünler", Icon: Package },
  { key: "orders", label: "Siparişler", Icon: ShoppingCart },
  { key: "order_items", label: "Sipariş Kalemleri", Icon: Boxes },
  { key: "returns", label: "İadeler", Icon: Undo2 },
  { key: "reviews", label: "Yorumlar", Icon: Star },
  { key: "competitors", label: "Rakip Ürünler", Icon: Radar },
];

// ─── KpiTile ──────────────────────────────────────────────────────────────────

interface KpiTileProps {
  label: string;
  count: number;
  Icon: LucideIcon;
}

function KpiTile({ label, count, Icon }: KpiTileProps) {
  const isEmpty = count === 0;

  return (
    <article
      className={cn(
        "rounded-xl border border-border bg-card p-5 flex flex-col gap-3",
        "transition-shadow hover:shadow-sm",
      )}
    >
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-muted-foreground">{label}</span>
        <span
          className="flex h-8 w-8 items-center justify-center rounded-md bg-primary/10"
          aria-hidden
        >
          <Icon className="h-4 w-4 text-primary" />
        </span>
      </div>
      <p className="text-3xl font-bold tracking-tight text-foreground">
        {formatNumber(count)}
      </p>
      {isEmpty && (
        <p className="text-xs text-muted-foreground">Henüz veri yok — yeni başlanmış!</p>
      )}
    </article>
  );
}

// ─── KpiSkeleton ──────────────────────────────────────────────────────────────

function KpiSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="rounded-xl border border-border bg-card p-5 flex flex-col gap-3 animate-pulse"
    >
      <div className="flex items-center justify-between">
        <div className="h-4 w-24 rounded-md bg-muted" />
        <div className="h-8 w-8 rounded-md bg-muted" />
      </div>
      <div className="h-8 w-20 rounded-md bg-muted" />
    </div>
  );
}

// ─── KpiError ─────────────────────────────────────────────────────────────────

interface KpiErrorProps {
  onRetry: () => void;
}

function KpiError({ onRetry }: KpiErrorProps) {
  return (
    <div
      role="alert"
      className="col-span-2 md:col-span-3 rounded-xl border border-destructive/30 bg-destructive/5 p-6 text-center"
    >
      <p className="text-sm font-medium text-destructive">KPI&apos;lar yüklenemedi</p>
      <p className="mt-1 text-xs text-muted-foreground">
        Backend&apos;e ulaşılamıyor. Bağlantını kontrol et.
      </p>
      <button
        type="button"
        onClick={onRetry}
        className={cn(
          "mt-4 rounded-md border border-border bg-card px-4 py-2 text-sm font-medium",
          "hover:bg-muted transition-colors",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2",
        )}
      >
        Tekrar dene
      </button>
    </div>
  );
}

// ─── KpiGrid (public export) ──────────────────────────────────────────────────

export function KpiGrid() {
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["dashboard", "counts"],
    queryFn: api.dashboard.counts,
    staleTime: 30_000,
  });

  return (
    <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
      {isLoading &&
        TILES.map((t) => <KpiSkeleton key={t.key} />)}

      {isError && <KpiError onRetry={() => void refetch()} />}

      {data &&
        TILES.map((t) => (
          <KpiTile key={t.key} label={t.label} count={data[t.key]} Icon={t.Icon} />
        ))}
    </div>
  );
}
