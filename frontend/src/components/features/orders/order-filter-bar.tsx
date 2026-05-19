"use client";

import { cn } from "@/lib/utils";

export interface OrderFilters {
  status: string;
  from_date: string;
  to_date: string;
}

interface Props {
  value: OrderFilters;
  onChange: (next: OrderFilters) => void;
}

const STATUS_OPTIONS = [
  { value: "", label: "Tüm durumlar" },
  { value: "hazırlanıyor", label: "Hazırlanıyor" },
  { value: "kargoda", label: "Kargoda" },
  { value: "teslim edildi", label: "Teslim Edildi" },
  { value: "iptal", label: "İptal" },
  { value: "iade", label: "İade" },
];

export function OrderFilterBar({ value, onChange }: Props) {
  const inputClasses = cn(
    "rounded-md border border-border bg-card px-3 py-2 text-sm",
    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
  );

  return (
    <div className="flex flex-wrap items-end gap-3 rounded-xl border border-border bg-card p-4">
      <div className="flex flex-col gap-1">
        <label htmlFor="status-filter" className="text-xs font-medium text-muted-foreground">
          Durum
        </label>
        <select
          id="status-filter"
          value={value.status}
          onChange={(e) => onChange({ ...value, status: e.target.value })}
          className={inputClasses}
        >
          {STATUS_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      </div>

      <div className="flex flex-col gap-1">
        <label htmlFor="from-date" className="text-xs font-medium text-muted-foreground">
          Başlangıç
        </label>
        <input
          id="from-date"
          type="date"
          value={value.from_date}
          onChange={(e) => onChange({ ...value, from_date: e.target.value })}
          className={inputClasses}
        />
      </div>

      <div className="flex flex-col gap-1">
        <label htmlFor="to-date" className="text-xs font-medium text-muted-foreground">
          Bitiş
        </label>
        <input
          id="to-date"
          type="date"
          value={value.to_date}
          onChange={(e) => onChange({ ...value, to_date: e.target.value })}
          className={inputClasses}
        />
      </div>

      <button
        type="button"
        onClick={() =>
          onChange({ status: "", from_date: "", to_date: "" })
        }
        className={cn(
          "rounded-md border border-border bg-muted/40 px-3 py-2 text-sm font-medium",
          "hover:bg-muted transition",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        )}
      >
        Sıfırla
      </button>
    </div>
  );
}
