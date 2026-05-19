"use client";

import { useCallback, useRef, useState } from "react";
import { toast } from "sonner";
import {
  api,
  ApiError,
  type ChatMessage,
  type ChatStreamFrame,
  type ChatToolCallFrame,
  type ChatToolResultFrame,
} from "@/lib/api/client";
import { usePageState } from "@/contexts/page-state-context";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface ChatToolInvocation {
  id: string;
  name: string;
  label: string;
  status: "pending" | "done";
  preview?: string;
}

/**
 * UI-side chat message — wire `ChatMessage` plus optional `toolCalls`
 * collected from the v2 SSE stream (additive frames the v1 endpoint never emits).
 */
export interface ChatUiMessage extends ChatMessage {
  toolCalls?: ChatToolInvocation[];
}

export interface UseStreamingChatReturn {
  messages: ChatUiMessage[];
  isStreaming: boolean;
  /** true while streaming OR during a post-429 cooldown */
  isDisabled: boolean;
  error: string | null;
  send: (content: string) => void;
  clear: () => void;
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function isDeltaFrame(frame: ChatStreamFrame): frame is { delta: string } {
  return "delta" in frame;
}

function isDoneFrame(
  frame: ChatStreamFrame,
): frame is { done: true; usage: { prompt_tokens: number; completion_tokens: number } } {
  return "done" in frame && frame.done === true;
}

function isErrorFrame(frame: ChatStreamFrame): frame is { error: string; code?: string } {
  return "error" in frame;
}

function isToolCallFrame(
  frame: ChatStreamFrame,
): frame is { tool_call: ChatToolCallFrame } {
  return "tool_call" in frame;
}

function isToolResultFrame(
  frame: ChatStreamFrame,
): frame is { tool_result: ChatToolResultFrame } {
  return "tool_result" in frame;
}

/**
 * CJK ve diğer Türkçe/Latin dışı script bloklarını delta'dan temizler.
 * Modelin yanlışlıkla Japonca/Çince karakter üretmesine karşı güvenlik ağı.
 * Unicode aralıkları: CJK Unified Ideographs, Hiragana, Katakana, CJK Compatibility vb.
 */
function sanitizeDelta(text: string): string {
  // eslint-disable-next-line no-control-regex
  return text.replace(/[⺀-⿿　-鿿豈-﫿︰-﹏＀-￯]/g, "");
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
  const { chatMessages: messages, setChatMessages: setMessages } = usePageState();
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [disabledUntil, setDisabledUntil] = useState<number | null>(null);

  const messagesRef = useRef<ChatUiMessage[]>(messages);
  messagesRef.current = messages;

  const cooldownTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const isDisabled =
    isStreaming || (disabledUntil !== null && Date.now() < disabledUntil);

  const send = useCallback((content: string) => {
    const trimmed = content.trim();
    if (!trimmed) return;
    if (isStreaming) return;
    if (disabledUntil !== null && Date.now() < disabledUntil) return;

    setError(null);

    const userMessage: ChatUiMessage = { role: "user", content: trimmed };
    const assistantPlaceholder: ChatUiMessage = { role: "assistant", content: "" };

    const nextMessages = [...messagesRef.current, userMessage, assistantPlaceholder];
    setMessages(nextMessages);
    setIsStreaming(true);

    // Backend payload must match wire-format ChatMessage[] (strip toolCalls)
    const payload: ChatMessage[] = [...messagesRef.current, userMessage].map(
      ({ role, content }) => ({ role, content }),
    );

    void (async () => {
      try {
        const stream = api.chat.streamV2(payload);

        for await (const frame of stream) {
          if (isDeltaFrame(frame)) {
            const clean = sanitizeDelta(frame.delta);
            if (!clean) continue;
            setMessages((prev) => {
              const updated = [...prev];
              const last = updated[updated.length - 1];
              if (last && last.role === "assistant") {
                updated[updated.length - 1] = {
                  ...last,
                  content: last.content + clean,
                };
              }
              return updated;
            });
          } else if (isToolCallFrame(frame)) {
            const tc = frame.tool_call;
            setMessages((prev) => {
              const updated = [...prev];
              const last = updated[updated.length - 1];
              if (last && last.role === "assistant") {
                const existing = last.toolCalls ?? [];
                // Aynı ID'li tool call zaten varsa ekleme
                if (existing.some((t) => t.id === tc.id)) return prev;
                updated[updated.length - 1] = {
                  ...last,
                  toolCalls: [
                    ...existing,
                    {
                      id: tc.id,
                      name: tc.name,
                      label: tc.label,
                      status: "pending",
                    },
                  ],
                };
              }
              return updated;
            });
          } else if (isToolResultFrame(frame)) {
            const tr = frame.tool_result;
            setMessages((prev) => {
              const updated = [...prev];
              const last = updated[updated.length - 1];
              if (last && last.role === "assistant" && last.toolCalls) {
                updated[updated.length - 1] = {
                  ...last,
                  toolCalls: last.toolCalls.map((tc) =>
                    tc.id === tr.id
                      ? { ...tc, status: "done", preview: tr.preview }
                      : tc,
                  ),
                };
              }
              return updated;
            });
          } else if (isDoneFrame(frame)) {
            // Stream finished cleanly
          } else if (isErrorFrame(frame)) {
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

          setMessages((prev) => {
            const last = prev[prev.length - 1];
            if (last && last.role === "assistant" && last.content === "") {
              return prev.slice(0, -1);
            }
            return prev;
          });
        } else {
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
  }, [setMessages]);

  return {
    messages,
    isStreaming,
    isDisabled,
    error,
    send,
    clear,
  };
}
