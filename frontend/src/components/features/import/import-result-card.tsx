"use client";

import { useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ImportResult } from "@/lib/api/client";

// Map backend source identifiers to Turkish display labels
const SOURCE_LABELS: Record<string, string> = {
  trendyol: "Trendyol Ürün Listesi",
  hepsiburada: "Hepsiburada Ürün Listesi",
  n11: "N11 Ürün Listesi",
  amazon: "Amazon Ürün Listesi",
  generic: "Genel CSV",
};

function sourceLabel(source: string): string {
  return SOURCE_LABELS[source.toLowerCase()] ?? source;
}

interface ImportResultCardProps {
  result: ImportResult;
}

export function ImportResultCard({ result }: ImportResultCardProps) {
  const [errorsOpen, setErrorsOpen] = useState(false);

  const hasErrors = result.errors.length > 0;
  const visibleErrors = result.errors.slice(0, 10);

  return (
    <div
      role="region"
      aria-label="İçe aktarma sonucu"
      className="rounded-xl border border-border bg-card p-4 shadow-sm space-y-3"
    >
      {/* Source label */}
      <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
        {sourceLabel(result.source)}
      </p>

      {/* Summary row */}
      <div className="flex flex-wrap items-center gap-4 text-sm">
        {/* Rows imported — green */}
        <span className="flex items-center gap-1.5 text-emerald-600 dark:text-emerald-400">
          <svg
            className="h-4 w-4 flex-shrink-0"
            viewBox="0 0 16 16"
            fill="none"
            aria-hidden
          >
            <circle cx="8" cy="8" r="7" stroke="currentColor" strokeWidth="1.5" />
            <path
              d="M5 8l2 2 4-4"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          <strong>{result.rows_ok}</strong> satır aktarıldı
        </span>

        {/* Skipped rows — amber */}
        {result.rows_skipped > 0 && (
          <span className="flex items-center gap-1.5 text-amber-600 dark:text-amber-400">
            <svg
              className="h-4 w-4 flex-shrink-0"
              viewBox="0 0 16 16"
              fill="none"
              aria-hidden
            >
              <circle cx="8" cy="8" r="7" stroke="currentColor" strokeWidth="1.5" />
              <path
                d="M8 5v3.5M8 10.5v.5"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinecap="round"
              />
            </svg>
            <strong>{result.rows_skipped}</strong> satır atlandı
          </span>
        )}

        {/* Total — gray */}
        <span className="text-muted-foreground">
          Toplam: <strong>{result.rows_total}</strong>
        </span>
      </div>

      {/* Error list (collapsible) */}
      {hasErrors && (
        <div className="rounded-lg border border-destructive/30 bg-destructive/5">
          <button
            type="button"
            aria-expanded={errorsOpen}
            aria-controls="import-error-list"
            onClick={() => setErrorsOpen((o) => !o)}
            className={cn(
              "flex w-full items-center justify-between px-3 py-2 text-sm font-medium text-destructive",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1",
            )}
          >
            <span>{result.errors.length} hata</span>
            {errorsOpen ? (
              <ChevronUp className="h-4 w-4" aria-hidden />
            ) : (
              <ChevronDown className="h-4 w-4" aria-hidden />
            )}
          </button>

          {errorsOpen && (
            <ul
              id="import-error-list"
              className="divide-y divide-destructive/10 px-3 pb-2 text-xs text-destructive/80"
            >
              {visibleErrors.map((err) => (
                <li key={err.row} className="py-1">
                  <span className="font-medium">Satır {err.row}:</span> {err.message}
                </li>
              ))}
              {result.errors.length > 10 && (
                <li className="py-1 text-muted-foreground">
                  ... ve {result.errors.length - 10} hata daha
                </li>
              )}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
