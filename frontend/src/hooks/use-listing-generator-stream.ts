"use client";

import { useCallback, useRef, useState } from "react";
import { api, type ListingGenerateRequest } from "@/lib/api/client";
import { parseListingOutput, type ParsedListing } from "@/lib/listing-parser";
import { handleSSEError } from "@/lib/sse-error";

export function useListingGenerator() {
  const [rawText, setRawText] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const reset = useCallback(() => {
    abortRef.current?.abort();
    setRawText("");
    setIsStreaming(false);
    setError(null);
  }, []);

  const generate = useCallback(async (input: ListingGenerateRequest) => {
    abortRef.current?.abort();
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    setRawText("");
    setIsStreaming(true);
    setError(null);

    try {
      const stream = api.products.generateListingStream(input, { signal: ctrl.signal });
      for await (const frame of stream) {
        if ("error" in frame) {
          const message = handleSSEError(frame);
          setError(message);
          break;
        }
        if ("delta" in frame) setRawText((prev) => prev + frame.delta);
        if ("done" in frame) break;
      }
    } catch (err: unknown) {
      if (err instanceof Error && err.name === "AbortError") return;
      setError("Bağlantı hatası.");
    } finally {
      setIsStreaming(false);
    }
  }, []);

  const parsed: ParsedListing = parseListingOutput(rawText);

  return { rawText, parsed, isStreaming, error, generate, reset };
}
