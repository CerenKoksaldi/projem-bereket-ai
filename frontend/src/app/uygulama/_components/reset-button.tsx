"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2, RefreshCcw } from "lucide-react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api/client";
import { cn } from "@/lib/utils";

export function ResetButton() {
  const queryClient = useQueryClient();

  const { mutate, isPending } = useMutation({
    mutationFn: api.demo.reset,
    onSuccess: () => {
      toast.success("Demo verisi sıfırlandı.");
      void queryClient.invalidateQueries({ queryKey: ["dashboard", "counts"] });
    },
    onError: (err: unknown) => {
      if (err instanceof ApiError && err.status === 429) {
        // Prefer the backend's Turkish message if available; fall back to local copy.
        const detail =
          typeof err.body === "object" &&
          err.body !== null &&
          "detail" in err.body &&
          typeof (err.body as Record<string, unknown>).detail === "string"
            ? (err.body as Record<string, string>).detail
            : "Demo sıfırlama dakikada bir kez yapılabilir.";
        toast.error(detail);
      } else {
        toast.error("Bir şey ters gitti. Lütfen tekrar dene.");
      }
    },
  });

  return (
    <div className="flex items-center gap-4">
      <button
        type="button"
        onClick={() => mutate()}
        disabled={isPending}
        aria-busy={isPending}
        className={cn(
          "inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2.5",
          "text-sm font-semibold text-primary-foreground",
          "transition-opacity hover:opacity-90 active:opacity-75",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2",
          "disabled:cursor-not-allowed disabled:opacity-50",
        )}
      >
        {isPending ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
            Sıfırlanıyor…
          </>
        ) : (
          <>
            <RefreshCcw className="h-4 w-4" aria-hidden />
            Demo verisini sıfırla
          </>
        )}
      </button>
      <p className="text-xs text-muted-foreground">
        Tüm tablolar temizlenir ve CSV&apos;den yeniden yüklenir.
      </p>
    </div>
  );
}
