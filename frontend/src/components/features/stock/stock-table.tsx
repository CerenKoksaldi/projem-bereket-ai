"use client";

import { useMemo, useState } from "react";
import { ArrowUpDown } from "lucide-react";
import type { ProductStockSummary } from "@/lib/api/client";
import { InfoTooltip } from "@/components/ui/info-tooltip";
import { cn } from "@/lib/utils";

interface Props {
  products: ProductStockSummary[];
  isLoading: boolean;
}

type SortKey = "name" | "stock" | "velocity" | "days";
type StatusFilter = "all" | "critical" | "ok";

export function StockTable({ products, isLoading }: Props) {
  const [sortKey, setSortKey] = useState<SortKey>("days");
  const [asc, setAsc] = useState(true);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");

  const sorted = useMemo(() => {
    const term = search.trim().toLowerCase();
    const filtered = products.filter((p) => {
      if (statusFilter === "critical" && !p.is_critical) return false;
      if (statusFilter === "ok" && p.is_critical) return false;
      if (term && !p.name.toLowerCase().includes(term)) return false;
      return true;
    });
    const copy = [...filtered];
    copy.sort((a, b) => {
      let av: number;
      let bv: number;
      switch (sortKey) {
        case "stock":
          av = a.stock_quantity;
          bv = b.stock_quantity;
          break;
        case "velocity":
          av = a.daily_velocity;
          bv = b.daily_velocity;
          break;
        case "days":
          av = a.days_of_supply ?? Number.MAX_SAFE_INTEGER;
          bv = b.days_of_supply ?? Number.MAX_SAFE_INTEGER;
          break;
        case "name":
        default:
          return asc
            ? a.name.localeCompare(b.name, "tr-TR", { numeric: true })
            : b.name.localeCompare(a.name, "tr-TR", { numeric: true });
      }
      return asc ? av - bv : bv - av;
    });
    return copy;
  }, [products, sortKey, asc, search, statusFilter]);

  function toggleSort(key: SortKey) {
    if (sortKey === key) setAsc(!asc);
    else {
      setSortKey(key);
      setAsc(true);
    }
  }

  if (isLoading) {
    return (
      <div className="rounded-xl border border-border bg-card p-6">
        <div className="space-y-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-8 animate-pulse rounded-md bg-muted/60" />
          ))}
        </div>
      </div>
    );
  }

  const inputClasses = cn(
    "rounded-md border border-border bg-card px-3 py-2 text-sm",
    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
  );

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end gap-3 rounded-xl border border-border bg-card p-3">
        <div className="flex flex-col gap-1 min-w-[200px] flex-1">
          <label htmlFor="stock-search" className="text-xs font-medium text-muted-foreground">
            Ara
          </label>
          <input
            id="stock-search"
            type="search"
            placeholder="Ürün adı…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className={inputClasses}
          />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor="stock-status" className="text-xs font-medium text-muted-foreground">
            Durum
          </label>
          <select
            id="stock-status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as StatusFilter)}
            className={inputClasses}
          >
            <option value="all">Hepsi</option>
            <option value="critical">Kritik</option>
            <option value="ok">Yeterli</option>
          </select>
        </div>
        <div className="ml-auto text-xs text-muted-foreground">
          {sorted.length.toLocaleString("tr-TR")} ürün
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border border-border bg-card">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
          <thead className="border-b border-border bg-muted/30 text-xs uppercase tracking-wide text-muted-foreground">
            <tr>
              <th className="w-8 px-3 py-3 text-right">#</th>
              <SortHeader label="Ürün" col="name" current={sortKey} asc={asc} onClick={toggleSort} />
              <th className="px-3 py-3 text-left">Kategori</th>
              <SortHeader label="Stok" col="stock" current={sortKey} asc={asc} onClick={toggleSort} right />
              <SortHeader label="Günlük Satış" col="velocity" current={sortKey} asc={asc} onClick={toggleSort} right />
              <SortHeader
                label="Tedarik (gün)"
                col="days"
                current={sortKey}
                asc={asc}
                onClick={toggleSort}
                right
                tooltip="Bu ürünün mevcut stoğunun, günlük satış hızına bölündüğünde kaç gün yeteceğini gösterir."
              />
              <th className="px-3 py-3 text-left">
                <span className="inline-flex items-center gap-1">
                  Durum
                  <InfoTooltip
                    ariaLabel="Durum açıklaması"
                    content="Yeterli: stok seviyesi ve satış hızı dengeli. Kritik: tedarik süresi düştü, yenilemeye dikkat."
                  />
                </span>
              </th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((p, index) => (
              <tr
                key={p.id}
                className={cn(
                  "border-b border-border last:border-0",
                  p.is_critical && "bg-red-50/50 dark:bg-red-950/30",
                )}
              >
                <td className="px-3 py-3 text-right text-xs tabular-nums text-muted-foreground">{index + 1}</td>
                <td className="px-3 py-3 font-medium">{p.name}</td>
                <td className="px-3 py-3 text-muted-foreground">{p.category}</td>
                <td className="px-3 py-3 text-right">{p.stock_quantity}</td>
                <td className="px-3 py-3 text-right">{p.daily_velocity.toFixed(2)}</td>
                <td className="px-3 py-3 text-right">
                  {p.days_of_supply !== null ? p.days_of_supply.toFixed(1) : "—"}
                </td>
                <td className="px-3 py-3">
                  {p.is_critical ? (
                    <span className="inline-flex rounded-full bg-red-100 px-2 py-0.5 text-[11px] font-medium text-red-900 dark:bg-red-950 dark:text-red-200">
                      Kritik
                    </span>
                  ) : (
                    <span className="inline-flex rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-medium text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200">
                      Yeterli
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      </div>
    </div>
  );
}

interface SortHeaderProps {
  label: string;
  col: SortKey;
  current: SortKey;
  asc: boolean;
  right?: boolean;
  onClick: (col: SortKey) => void;
  tooltip?: string;
}

function SortHeader({ label, col, current, asc, right, onClick, tooltip }: SortHeaderProps) {
  const isActive = current === col;
  return (
    <th className={cn("px-3 py-3", right ? "text-right" : "text-left")}>
      <span className={cn("inline-flex items-center gap-1", right && "justify-end")}>
        <button
          type="button"
          onClick={() => onClick(col)}
          className={cn(
            "inline-flex items-center gap-1 hover:text-foreground transition",
            isActive && "text-foreground",
          )}
        >
          {label}
          <ArrowUpDown className={cn("h-3 w-3", isActive && (asc ? "" : "rotate-180"))} />
        </button>
        {tooltip && (
          <InfoTooltip ariaLabel={`${label} açıklaması`} content={tooltip} />
        )}
      </span>
    </th>
  );
}
