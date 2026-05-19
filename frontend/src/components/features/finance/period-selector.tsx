"use client";

import { cn } from "@/lib/utils";

export type FinancePeriod = "7d" | "30d" | "all";

const OPTIONS: { value: FinancePeriod; label: string }[] = [
  { value: "7d", label: "Son 7 Gün" },
  { value: "30d", label: "Son 30 Gün" },
  { value: "all", label: "Tüm Zamanlar" },
];

interface Props {
  value: FinancePeriod;
  onChange: (next: FinancePeriod) => void;
}

export function PeriodSelector({ value, onChange }: Props) {
  return (
    <div
      role="group"
      aria-label="Finans dönemi"
      className="inline-flex rounded-lg border border-border bg-muted/40 p-0.5"
    >
      {OPTIONS.map((o) => (
        <button
          key={o.value}
          type="button"
          onClick={() => onChange(o.value)}
          aria-pressed={value === o.value}
          className={cn(
            "rounded-md px-3 py-1.5 text-xs font-medium transition",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            value === o.value
              ? "bg-card text-foreground shadow-sm"
              : "text-muted-foreground hover:text-foreground",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
