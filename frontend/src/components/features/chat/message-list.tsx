"use client";

import { useEffect, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { MessageSquareText } from "lucide-react";
import { api } from "@/lib/api/client";
import type { ChatUiMessage } from "@/hooks/use-streaming-chat";
import { cn } from "@/lib/utils";
import { MessageBubble } from "./message";

// ─── Types ────────────────────────────────────────────────────────────────────

interface MessageListProps {
  messages: ChatUiMessage[];
  isStreaming: boolean;
  isDisabled: boolean;
  onQuickQuestion: (text: string) => void;
}

// ─── Quick-question chip ──────────────────────────────────────────────────────

interface QuickChipProps {
  text: string;
  disabled: boolean;
  onClick: () => void;
}

function QuickChip({ text, disabled, onClick }: QuickChipProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={cn(
        "rounded-full border border-border bg-card px-4 py-2 text-sm transition-colors",
        "hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2",
        "disabled:cursor-not-allowed disabled:opacity-50",
        "text-left",
      )}
    >
      {text}
    </button>
  );
}

// ─── Empty state ──────────────────────────────────────────────────────────────

interface EmptyStateProps {
  isDisabled: boolean;
  onQuickQuestion: (text: string) => void;
}

function EmptyState({ isDisabled, onQuickQuestion }: EmptyStateProps) {
  const { data, isError } = useQuery({
    queryKey: ["chat", "quickQuestions"],
    queryFn: api.chat.quickQuestions,
    staleTime: Infinity,
    retry: 2,
  });

  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-6 px-4 py-12 text-center">
      {/* Hero icon */}
      <div
        className="flex h-16 w-16 items-center justify-center rounded-2xl bg-primary/10"
        aria-hidden
      >
        <MessageSquareText className="h-8 w-8 text-primary" />
      </div>

      {/* Welcome copy */}
      <div className="max-w-sm space-y-2">
        <h2 className="text-xl font-semibold tracking-tight">
          Sanal CEO&apos;na merhaba de
        </h2>
        <p className="text-sm text-muted-foreground">
          İşletme verini bilen bir asistanla sohbet etmeye hazırsın.
          Aşağıdan bir soruyu seç veya kendi sorunuzu yazın.
        </p>
      </div>

      {/* Quick-question chips */}
      {data && data.items.length > 0 && (
        <div
          className="flex flex-wrap justify-center gap-2"
          role="group"
          aria-label="Hızlı sorular"
        >
          {data.items.map((q) => (
            <QuickChip
              key={q}
              text={q}
              disabled={isDisabled}
              onClick={() => onQuickQuestion(q)}
            />
          ))}
        </div>
      )}

      {/* If quick-questions failed, show nothing — not a critical error */}
      {isError && null}
    </div>
  );
}

// ─── MessageList ──────────────────────────────────────────────────────────────

export function MessageList({
  messages,
  isStreaming,
  isDisabled,
  onQuickQuestion,
}: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  // Last message content length — so we scroll as tokens arrive mid-stream
  const lastContent = messages[messages.length - 1]?.content ?? "";

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, lastContent]);

  const isEmpty = messages.length === 0;

  return (
    <div
      role="log"
      aria-live="polite"
      aria-atomic="false"
      aria-label="Sohbet geçmişi"
      className="flex flex-1 flex-col overflow-y-auto"
    >
      {isEmpty ? (
        <EmptyState isDisabled={isDisabled} onQuickQuestion={onQuickQuestion} />
      ) : (
        <div className="flex flex-col gap-4 px-4 py-4">
          {messages.map((msg, idx) => {
            const isLastMessage = idx === messages.length - 1;
            const isStreamingThisMessage =
              isStreaming && isLastMessage && msg.role === "assistant";

            return (
              <MessageBubble
                key={idx}
                role={msg.role}
                content={msg.content}
                isStreaming={isStreamingThisMessage}
                toolCalls={msg.toolCalls}
              />
            );
          })}
          {/* Scroll anchor */}
          <div ref={bottomRef} aria-hidden="true" />
        </div>
      )}
    </div>
  );
}
