"use client";

import { cn } from "@/lib/utils";

// ─── Types ────────────────────────────────────────────────────────────────────

interface MessageBubbleProps {
  role: "user" | "assistant";
  content: string;
  /** True when this is the trailing message and tokens are still arriving */
  isStreaming?: boolean;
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

// ─── MessageBubble ────────────────────────────────────────────────────────────

export function MessageBubble({ role, content, isStreaming = false }: MessageBubbleProps) {
  const isUser = role === "user";
  const showTyping = isStreaming && content === "";

  return (
    <article
      role="article"
      aria-label={isUser ? "Sen:" : "BereketAI:"}
      className={cn(
        "flex",
        isUser ? "justify-end" : "justify-start",
      )}
    >
      {/* Screen-reader-only role label */}
      <span className="sr-only">{isUser ? "Sen" : "BereketAI"}:</span>

      <div
        className={cn(
          "max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed",
          isUser
            ? "rounded-tr-sm bg-primary text-primary-foreground"
            : "rounded-tl-sm border border-border bg-card text-card-foreground",
          "whitespace-pre-wrap break-words",
        )}
      >
        {showTyping ? <TypingIndicator /> : content}
      </div>
    </article>
  );
}
