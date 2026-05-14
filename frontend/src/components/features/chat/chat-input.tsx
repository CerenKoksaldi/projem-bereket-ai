"use client";

import {
  type KeyboardEvent,
  type ChangeEvent,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { Loader2, Send } from "lucide-react";
import { cn } from "@/lib/utils";

// ─── Constants ────────────────────────────────────────────────────────────────

const MAX_CHARS = 4000;
/** Approximate max-height in pixels for ~6 lines of text (line-height ≈ 24px). */
const MAX_TEXTAREA_HEIGHT = 144;

// ─── Types ────────────────────────────────────────────────────────────────────

interface ChatInputProps {
  onSend: (content: string) => void;
  disabled: boolean;
  isStreaming: boolean;
  /** Ref to the textarea so parent can programmatically focus it. */
  inputRef?: React.RefObject<HTMLTextAreaElement>;
}

// ─── ChatInput ────────────────────────────────────────────────────────────────

export function ChatInput({
  onSend,
  disabled,
  isStreaming,
  inputRef: externalRef,
}: ChatInputProps) {
  const [value, setValue] = useState("");
  const internalRef = useRef<HTMLTextAreaElement>(null);
  const textareaRef = externalRef ?? internalRef;

  const charCount = value.length;
  const isOverLimit = charCount > MAX_CHARS;
  const canSubmit = !disabled && !isOverLimit && charCount > 0;

  // Auto-resize the textarea as the user types
  const resize = useCallback(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, MAX_TEXTAREA_HEIGHT)}px`;
  }, [textareaRef]);

  useEffect(() => {
    resize();
  }, [value, resize]);

  const handleSubmit = useCallback(() => {
    if (!canSubmit) return;
    const trimmed = value.trim();
    if (!trimmed) return;
    onSend(trimmed);
    setValue("");
    // Reset height after clearing
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
  }, [canSubmit, value, onSend, textareaRef]);

  const handleKeyDown = useCallback(
    (e: KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        handleSubmit();
      }
    },
    [handleSubmit],
  );

  const handleChange = useCallback((e: ChangeEvent<HTMLTextAreaElement>) => {
    setValue(e.target.value);
  }, []);

  return (
    <div className="border-t border-border bg-background px-4 py-3">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleSubmit();
        }}
        className="relative flex items-end gap-2"
      >
        {/* Visually-hidden label satisfies WCAG 1.3.1 */}
        <label htmlFor="chat-textarea" className="sr-only">
          Mesajınızı yazın
        </label>

        <textarea
          id="chat-textarea"
          ref={textareaRef}
          value={value}
          onChange={handleChange}
          onKeyDown={handleKeyDown}
          disabled={disabled}
          rows={1}
          placeholder="Bir soru sor… (Enter ile gönder, Shift+Enter yeni satır)"
          aria-label="Mesajınızı yazın"
          aria-describedby="chat-char-count"
          className={cn(
            "flex-1 resize-none rounded-xl border border-input bg-card px-4 py-3 text-sm",
            "placeholder:text-muted-foreground",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            "disabled:cursor-not-allowed disabled:opacity-50",
            "overflow-y-auto",
            "transition-colors",
          )}
          style={{ maxHeight: MAX_TEXTAREA_HEIGHT }}
        />

        {/* Send button */}
        <button
          type="submit"
          disabled={!canSubmit}
          aria-label="Gönder"
          className={cn(
            "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl",
            "bg-primary text-primary-foreground",
            "transition-opacity hover:opacity-90",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2",
            "disabled:cursor-not-allowed disabled:opacity-40",
          )}
        >
          {isStreaming ? (
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
          ) : (
            <Send className="h-4 w-4" aria-hidden />
          )}
        </button>
      </form>

      {/* Character counter */}
      <p
        id="chat-char-count"
        className={cn(
          "mt-1 text-right text-xs",
          isOverLimit ? "text-destructive" : "text-muted-foreground",
        )}
        aria-live="polite"
        aria-atomic="true"
      >
        {charCount}/{MAX_CHARS}
      </p>
    </div>
  );
}
