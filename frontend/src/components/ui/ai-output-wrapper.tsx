"use client";

import { Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";

interface AIOutputWrapperProps {
  children: React.ReactNode;
  showDisclaimer?: boolean;
  className?: string;
}

export function AIOutputWrapper({
  children,
  showDisclaimer = true,
  className,
}: AIOutputWrapperProps) {
  return (
    <div className={cn("space-y-2", className)}>
      {children}
      {showDisclaimer && (
        <div className="border-t border-border/60 pt-2 flex items-center gap-1.5 text-xs text-muted-foreground">
          <Sparkles className="h-3 w-3 shrink-0" aria-hidden />
          <span>Bu içerik yapay zekâ tarafından üretilmiştir. Nihai karar size aittir.</span>
        </div>
      )}
    </div>
  );
}
