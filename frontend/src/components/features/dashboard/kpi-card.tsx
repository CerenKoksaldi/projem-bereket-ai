"use client";

import { InfoTooltip } from "@/components/ui/info-tooltip";
import { cn } from "@/lib/utils";

export interface KpiCardProps {
  label: string;
  value: string;
  subValue?: string;
  trend?: "up" | "down" | "neutral";
  isLoading?: boolean;
  tooltip?: string;
}

function TrendBadge({ trend }: { trend: NonNullable<KpiCardProps["trend"]> }) {
  const config = {
    up: {
      symbol: "▲",
      className: "text-emerald-600 bg-emerald-50 dark:bg-emerald-950 dark:text-emerald-400",
      label: "artış",
    },
    down: {
      symbol: "▼",
      className: "text-destructive bg-destructive/10",
      label: "düşüş",
    },
    neutral: {
      symbol: "–",
      className: "text-muted-foreground bg-muted",
      label: "değişim yok",
    },
  }[trend];

  return (
    <span
      className={cn(
        "inline-flex items-center gap-0.5 rounded-full px-1.5 py-0.5 text-[10px] font-semibold",
        config.className,
      )}
      aria-label={config.label}
    >
      {config.symbol}
    </span>
  );
}

function KpiCardSkeleton() {
  return (
    <article
      aria-hidden="true"
      className="animate-pulse rounded-xl border border-border bg-card p-5 flex flex-col gap-3 min-h-[96px]"
    >
      <div className="h-3.5 w-24 rounded-md bg-muted" />
      <div className="h-8 w-32 rounded-md bg-muted" />
      <div className="h-3 w-16 rounded-md bg-muted" />
    </article>
  );
}

export function KpiCard({
  label,
  value,
  subValue,
  trend,
  isLoading = false,
  tooltip,
}: KpiCardProps) {
  if (isLoading) {
    return <KpiCardSkeleton />;
  }

  return (
    <article
      className={cn(
        "rounded-xl border border-border bg-card p-5 flex flex-col gap-2",
        "transition-shadow hover:shadow-sm",
      )}
    >
      <span className="flex items-center gap-1 text-xs font-medium text-muted-foreground">
        {label}
        {tooltip && <InfoTooltip content={tooltip} ariaLabel={`${label} açıklaması`} />}
      </span>
      <div className="flex items-center gap-2">
        <p className="text-2xl font-bold tracking-tight text-foreground">{value}</p>
        {trend && <TrendBadge trend={trend} />}
      </div>
      {subValue && (
        <span className="text-xs text-muted-foreground">{subValue}</span>
      )}
    </article>
  );
}
