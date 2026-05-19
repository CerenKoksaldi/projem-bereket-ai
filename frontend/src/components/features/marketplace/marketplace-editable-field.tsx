"use client";

import { useState, useRef, useEffect } from "react";
import { Check, Pencil } from "lucide-react";
import { cn } from "@/lib/utils";

interface Props {
  value: string;
  displayValue: string;
  ariaLabel: string;
  onConfirm: (raw: string) => void;
  isPending?: boolean;
}

export function MarketplaceEditableField({
  value,
  displayValue,
  ariaLabel,
  onConfirm,
  isPending = false,
}: Props) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(value);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (editing) {
      setDraft(value);
      inputRef.current?.focus();
      inputRef.current?.select();
    }
  }, [editing, value]);

  function handleConfirm() {
    if (draft !== value) {
      onConfirm(draft);
    }
    setEditing(false);
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Enter") handleConfirm();
    if (e.key === "Escape") setEditing(false);
  }

  if (editing) {
    return (
      <span className="inline-flex items-center gap-1">
        <input
          ref={inputRef}
          type="number"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={handleKeyDown}
          onBlur={handleConfirm}
          aria-label={ariaLabel}
          className={cn(
            "w-24 rounded border border-border bg-background px-2 py-0.5 text-sm",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          )}
        />
        <button
          type="button"
          onClick={handleConfirm}
          aria-label={`${ariaLabel} onayla`}
          className={cn(
            "rounded p-0.5 text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-950",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          )}
        >
          <Check className="h-3.5 w-3.5" aria-hidden />
        </button>
      </span>
    );
  }

  return (
    <button
      type="button"
      onClick={() => setEditing(true)}
      disabled={isPending}
      aria-label={`${ariaLabel} duzenle: ${displayValue}`}
      className={cn(
        "group inline-flex items-center gap-1 rounded px-1 -mx-1 text-sm font-medium",
        "hover:bg-muted transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        isPending && "opacity-50 cursor-not-allowed",
      )}
    >
      {displayValue}
      <Pencil
        className="h-3 w-3 text-muted-foreground opacity-0 group-hover:opacity-100 transition"
        aria-hidden
      />
    </button>
  );
}
