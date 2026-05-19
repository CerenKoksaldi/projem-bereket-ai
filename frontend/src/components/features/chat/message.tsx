"use client";

import { Wrench, Check } from "lucide-react";
import { cn } from "@/lib/utils";
import { AIOutputWrapper } from "@/components/ui/ai-output-wrapper";
import type { ChatToolInvocation } from "@/hooks/use-streaming-chat";

// ─── Types ────────────────────────────────────────────────────────────────────

interface MessageBubbleProps {
  role: "user" | "assistant";
  content: string;
  /** True when this is the trailing message and tokens are still arriving */
  isStreaming?: boolean;
  /** Tool calls invoked by the assistant for this message (v2 chat only). */
  toolCalls?: ChatToolInvocation[];
}

// ─── Loading indicator (3-dot animation) ─────────────────────────────────────

function TypingIndicator() {
  return (
    <span
      className="inline-flex items-center gap-1"
      aria-label="BereketAI yanıt yazıyor"
    >
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          aria-hidden="true"
          className={cn(
            "inline-block h-2 w-2 rounded-full bg-current opacity-60",
            "animate-bounce",
          )}
          style={{
            animationDelay: `${i * 150}ms`,
            animationDuration: "900ms",
          }}
        />
      ))}
    </span>
  );
}

// ─── Tool-call chip ──────────────────────────────────────────────────────────

function ToolChip({ invocation }: { invocation: ChatToolInvocation }) {
  const isPending = invocation.status === "pending";
  return (
    <span
      title={invocation.preview ?? invocation.label}
      className={cn(
        "inline-flex max-w-full items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-medium",
        isPending
          ? "bg-primary/10 text-primary"
          : "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200",
      )}
    >
      {isPending ? (
        <Wrench className="h-3 w-3 animate-pulse" aria-hidden />
      ) : (
        <Check className="h-3 w-3" aria-hidden />
      )}
      <span className="truncate">
        {isPending ? `${invocation.label}…` : invocation.label}
      </span>
    </span>
  );
}

// ─── MessageBubble ────────────────────────────────────────────────────────────

export function MessageBubble({
  role,
  content,
  isStreaming = false,
  toolCalls,
}: MessageBubbleProps) {
  const isUser = role === "user";
  const hasTools = !isUser && toolCalls && toolCalls.length > 0;
  const showTyping = isStreaming && content === "" && !hasTools;

  return (
    <article
      role="article"
      aria-label={isUser ? "Sen:" : "BereketAI:"}
      className={cn("flex", isUser ? "justify-end" : "justify-start")}
    >
      <span className="sr-only">{isUser ? "Sen" : "BereketAI"}:</span>

      {isUser ? (
        <div
          className={cn(
            "max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed",
            "rounded-tr-sm bg-primary text-primary-foreground",
            "whitespace-pre-wrap break-words",
          )}
        >
          {content}
        </div>
      ) : (
        <AIOutputWrapper>
          <div className="flex max-w-[80%] flex-col gap-1.5">
            {hasTools && (
              <div
                className="flex flex-wrap gap-1.5"
                aria-label="Asistanın çalıştırdığı araçlar"
              >
                {toolCalls!.map((tc) => (
                  <ToolChip key={tc.id} invocation={tc} />
                ))}
              </div>
            )}
            <div
              className={cn(
                "rounded-2xl px-4 py-3 text-sm leading-relaxed",
                "rounded-tl-sm border border-border bg-card text-card-foreground",
                "whitespace-pre-wrap break-words",
              )}
            >
              {showTyping ? <TypingIndicator /> : content}
            </div>
          </div>
        </AIOutputWrapper>
      )}
    </article>
  );
}
