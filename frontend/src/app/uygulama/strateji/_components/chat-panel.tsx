"use client";

import { useCallback, useRef } from "react";
import { Trash2 } from "lucide-react";
import { useStreamingChat } from "@/hooks/use-streaming-chat";
import { MessageList } from "@/components/features/chat/message-list";
import { ChatInput } from "@/components/features/chat/chat-input";
import { cn } from "@/lib/utils";

// ─── ChatPanel ────────────────────────────────────────────────────────────────
//
// Client-side island that wires the streaming-chat hook with the chat UI.
// The parent page.tsx is a Server Component; this is the only client boundary.

export function ChatPanel() {
  const { messages, isStreaming, isDisabled, send, clear } =
    useStreamingChat();

  const inputRef = useRef<HTMLTextAreaElement>(null);

  // When a quick-question chip is clicked, submit it and then focus the input
  const handleQuickQuestion = useCallback(
    (text: string) => {
      send(text);
      // Defer focus so it happens after React re-renders the disabled state
      setTimeout(() => inputRef.current?.focus(), 50);
    },
    [send],
  );

  const handleSend = useCallback(
    (content: string) => {
      send(content);
    },
    [send],
  );

  const hasSomeMessages = messages.length > 0;

  return (
    <div
      className={cn(
        "flex flex-1 flex-col overflow-hidden rounded-xl border border-border bg-background",
        "min-h-0", // critical: prevents flex child from overflowing its container
      )}
    >
      {/* Toolbar — only visible once there are messages */}
      {hasSomeMessages && (
        <div className="flex items-center justify-end border-b border-border px-4 py-2">
          <button
            type="button"
            onClick={clear}
            disabled={isStreaming}
            className={cn(
              "flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs text-muted-foreground",
              "hover:bg-muted hover:text-foreground transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              "disabled:cursor-not-allowed disabled:opacity-50",
            )}
            aria-label="Sohbeti temizle"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden />
            Sohbeti temizle
          </button>
        </div>
      )}

      {/* Message list — takes remaining vertical space and scrolls internally */}
      <MessageList
        messages={messages}
        isStreaming={isStreaming}
        isDisabled={isDisabled}
        onQuickQuestion={handleQuickQuestion}
      />

      {/* Input — pinned to the bottom */}
      <ChatInput
        onSend={handleSend}
        disabled={isDisabled}
        isStreaming={isStreaming}
        inputRef={inputRef}
      />
    </div>
  );
}
