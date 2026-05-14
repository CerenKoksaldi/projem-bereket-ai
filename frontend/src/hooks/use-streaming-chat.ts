"use client";

import { useCallback, useRef, useState } from "react";
import { toast } from "sonner";
import { api, ApiError, type ChatMessage, type ChatStreamFrame } from "@/lib/api/client";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface UseStreamingChatReturn {
  messages: ChatMessage[];
  isStreaming: boolean;
  /** true while streaming OR during a post-429 cooldown */
  isDisabled: boolean;
  error: string | null;
  send: (content: string) => void;
  clear: () => void;
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

/** Narrow a raw ChatStreamFrame discriminated union into its variant. */
function isDeltaFrame(
  frame: ChatStreamFrame,
): frame is { delta: string } {
  return "delta" in frame;
}

function isDoneFrame(
  frame: ChatStreamFrame,
): frame is { done: true; usage: { prompt_tokens: number; completion_tokens: number } } {
  return "done" in frame && frame.done === true;
}

function isErrorFrame(frame: ChatStreamFrame): frame is { error: string } {
  return "error" in frame;
}

/** Read the Turkish `detail` string from a FastAPI error body, falling back to a default. */
function extractDetail(body: unknown, fallback: string): string {
  if (
    body !== null &&
    typeof body === "object" &&
    "detail" in body &&
    typeof (body as Record<string, unknown>).detail === "string"
  ) {
    return (body as { detail: string }).detail;
  }
  return fallback;
}

// ─── Hook ─────────────────────────────────────────────────────────────────────

export function useStreamingChat(): UseStreamingChatReturn {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Timestamp (ms) until which the input should remain disabled after a 429
  const [disabledUntil, setDisabledUntil] = useState<number | null>(null);

  // Ref to allow send() to access the latest messages without closure staleness
  const messagesRef = useRef<ChatMessage[]>(messages);
  messagesRef.current = messages;

  // Re-enable after a 429 cooldown
  const cooldownTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const isDisabled =
    isStreaming || (disabledUntil !== null && Date.now() < disabledUntil);

  const send = useCallback((content: string) => {
    const trimmed = content.trim();
    if (!trimmed) return;
    if (isStreaming) return;
    if (disabledUntil !== null && Date.now() < disabledUntil) return;

    setError(null);

    // Optimistically add the user message and an empty assistant placeholder
    const userMessage: ChatMessage = { role: "user", content: trimmed };
    const assistantPlaceholder: ChatMessage = { role: "assistant", content: "" };

    const nextMessages = [...messagesRef.current, userMessage, assistantPlaceholder];
    setMessages(nextMessages);

    setIsStreaming(true);

    // The payload sent to the backend excludes the empty assistant placeholder
    const payload: ChatMessage[] = [...messagesRef.current, userMessage];

    // Fire-and-forget async IIFE so the hook stays synchronous
    void (async () => {
      try {
        const stream = api.chat.stream(payload);

        for await (const frame of stream) {
          if (isDeltaFrame(frame)) {
            // Append delta to the last (assistant) message
            setMessages((prev) => {
              const updated = [...prev];
              const last = updated[updated.length - 1];
              if (last && last.role === "assistant") {
                updated[updated.length - 1] = {
                  ...last,
                  content: last.content + frame.delta,
                };
              }
              return updated;
            });
          } else if (isDoneFrame(frame)) {
            // Stream finished cleanly — nothing extra needed; break handled by generator
          } else if (isErrorFrame(frame)) {
            // Mid-stream error: surface as toast, leave partial content in place
            const msg = frame.error;
            setError(msg);
            toast.error(msg);
            break;
          }
        }
      } catch (err) {
        if (err instanceof ApiError) {
          if (err.status === 429) {
            const msg = extractDetail(
              err.body,
              "Strateji odası dakikada en fazla 30 mesaj yanıtlayabilir. Biraz bekleyip tekrar deneyin.",
            );
            setError(msg);
            toast.error(msg);

            // Disable input for 2 seconds
            const until = Date.now() + 2_000;
            setDisabledUntil(until);
            if (cooldownTimer.current) clearTimeout(cooldownTimer.current);
            cooldownTimer.current = setTimeout(() => {
              setDisabledUntil(null);
            }, 2_000);
          } else if (err.status === 503) {
            const msg = extractDetail(
              err.body,
              "Asistan şu an cevap veremiyor. Tekrar deneyin.",
            );
            setError(msg);
            toast.error(msg);
          } else if (err.status === 400) {
            const msg = extractDetail(err.body, "Mesaj formatı geçersiz.");
            setError(msg);
            toast.error(msg);
          } else {
            const msg = "Bağlantı sorunu. Tekrar dene.";
            setError(msg);
            toast.error(msg);
          }

          // Pop the empty assistant placeholder if nothing was streamed
          setMessages((prev) => {
            const last = prev[prev.length - 1];
            if (last && last.role === "assistant" && last.content === "") {
              return prev.slice(0, -1);
            }
            return prev;
          });
        } else {
          // Non-ApiError (e.g. AbortError from signal) — silently discard
          setMessages((prev) => {
            const last = prev[prev.length - 1];
            if (last && last.role === "assistant" && last.content === "") {
              return prev.slice(0, -1);
            }
            return prev;
          });
        }
      } finally {
        setIsStreaming(false);
      }
    })();
  }, [isStreaming, disabledUntil]);

  const clear = useCallback(() => {
    setMessages([]);
    setError(null);
  }, []);

  return {
    messages,
    isStreaming,
    isDisabled,
    error,
    send,
    clear,
  };
}
