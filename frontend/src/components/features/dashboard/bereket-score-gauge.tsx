"use client";

import { RadialBarChart, RadialBar, ResponsiveContainer } from "recharts";
import { cn } from "@/lib/utils";
import type { BereketSkoru } from "@/lib/api/client";
import { InfoTooltip } from "@/components/ui/info-tooltip";

export interface BereketScoreGaugeProps {
  score: number;
  sub: BereketSkoru;
  isLoading?: boolean;
}

function scoreColor(score: number): string {
  if (score >= 70) return "hsl(142 76% 36%)";
  if (score >= 50) return "hsl(38 92% 50%)";
  return "hsl(var(--destructive))";
}

function scoreTailwindText(score: number): string {
  if (score >= 70) return "text-emerald-600 dark:text-emerald-400";
  if (score >= 50) return "text-amber-600 dark:text-amber-400";
  return "text-destructive";
}

function SubScoreRow({ label, value }: { label: string; value: number }) {
  const clamped = Math.max(0, Math.min(100, value));
  return (
    <div className="flex items-center gap-2">
      <span className="w-20 shrink-0 text-xs text-muted-foreground">{label}</span>
      <div
        className="relative h-1.5 flex-1 overflow-hidden rounded-full bg-muted"
        role="presentation"
      >
        <div
          className="absolute inset-y-0 left-0 rounded-full bg-primary/70"
          style={{ width: `${clamped}%` }}
        />
      </div>
      <span className="w-7 shrink-0 text-right text-[10px] tabular-nums text-muted-foreground">
        {Math.round(clamped)}
      </span>
    </div>
  );
}

function GaugeSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="animate-pulse flex flex-col items-center gap-4 rounded-xl border border-border bg-card p-5"
    >
      <div className="h-40 w-40 rounded-full bg-muted" />
      <div className="h-4 w-24 rounded-md bg-muted" />
      <div className="w-full space-y-2">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="h-3 rounded-md bg-muted" />
        ))}
      </div>
    </div>
  );
}

export function BereketScoreGauge({
  score,
  sub,
  isLoading = false,
}: BereketScoreGaugeProps) {
  if (isLoading) {
    return <GaugeSkeleton />;
  }

  const clamped = Math.max(0, Math.min(100, score));
  const color = scoreColor(clamped);

  // RadialBarChart renders multiple bars from the data array.
  // We use two entries: track (always 100) rendered first at low opacity,
  // then value rendered on top. Both share the same dataKey.
  // The chart's startAngle/endAngle defines the 270° gauge arc.
  const chartData = [
    { name: "value", value: clamped, fill: color },
    { name: "track", value: 100, fill: "hsl(var(--muted))" },
  ];

  return (
    <article className="flex flex-col items-center gap-4 rounded-xl border border-border bg-card p-5">
      <div
        role="meter"
        aria-label={`Bereket Skoru: ${Math.round(clamped)} / 100`}
        aria-valuenow={Math.round(clamped)}
        aria-valuemin={0}
        aria-valuemax={100}
        className="relative h-40 w-40"
      >
        <ResponsiveContainer width="100%" height="100%">
          <RadialBarChart
            cx="50%"
            cy="50%"
            innerRadius="65%"
            outerRadius="100%"
            startAngle={225}
            endAngle={-45}
            data={chartData}
            barSize={14}
          >
            <RadialBar
              dataKey="value"
              cornerRadius={7}
              isAnimationActive
              animationDuration={800}
            />
          </RadialBarChart>
        </ResponsiveContainer>
        {/* Score label centred inside the arc */}
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <span
            className={cn(
              "text-3xl font-bold tabular-nums leading-none",
              scoreTailwindText(clamped),
            )}
          >
            {Math.round(clamped)}
          </span>
          <span className="mt-0.5 text-[10px] text-muted-foreground">/ 100</span>
        </div>
      </div>

      <p className="inline-flex items-center gap-1 text-sm font-semibold text-foreground">
        Bereket Skoru
        <InfoTooltip
          ariaLabel="Bereket Skoru açıklaması"
          content="Bereket Skoru; Finansal Sağlık, Operasyonel Akıcılık, Büyüme İvmesi ve Müşteri Memnuniyeti alt metriklerinin sektörel hedeflere göre ağırlıklı ortalamasıdır."
        />
      </p>

      <div className="w-full space-y-2">
        <SubScoreRow label="Finansal" value={sub.finans} />
        <SubScoreRow label="Operasyon" value={sub.operasyon} />
        <SubScoreRow label="Müşteri" value={sub.musteri} />
        <SubScoreRow label="Büyüme" value={sub.buyume} />
      </div>
    </article>
  );
}
