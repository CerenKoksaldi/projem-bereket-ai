import { toast } from "sonner";

export type SSEErrorCode = "budget_exceeded" | "upstream_error" | "validation_error";

const ERROR_MESSAGES: Record<SSEErrorCode, string> = {
  budget_exceeded: "Günlük AI kullanım limitine ulaşıldı. Yarın tekrar deneyin.",
  upstream_error: "AI yanıt alınamadı. Lütfen tekrar deneyin.",
  validation_error: "İstek geçersiz. Sayfayı yenileyin.",
};

export interface SSEErrorFrame {
  error?: string;
  code?: string;
}

/**
 * Handle an SSE error frame: show a toast and return a user-facing message.
 *
 * Falls back to `frame.error` text or the upstream_error default when no
 * recognized code is present (backwards compatibility with legacy frames).
 */
export function handleSSEError(frame: SSEErrorFrame): string {
  const code = frame.code as SSEErrorCode | undefined;
  const message = (code && ERROR_MESSAGES[code]) ?? frame.error ?? ERROR_MESSAGES.upstream_error;
  toast.error(message);
  return message;
}
