"use client";

import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, CircleAlert, CircleHelp, Loader2 } from "lucide-react";
import { api, type HealthResponse } from "@/lib/api/client";

const labels: Record<string, string> = {
  ok: "Bağlı",
  error: "Hata",
  skipped: "Atlandı",
  degraded: "Kısmi",
};

function StatusIcon({ status }: { status: HealthResponse["db"] | HealthResponse["groq"] }) {
  if (status === "ok") return <CheckCircle2 className="h-4 w-4 text-emerald-600" />;
  if (status === "error") return <CircleAlert className="h-4 w-4 text-destructive" />;
  return <CircleHelp className="h-4 w-4 text-muted-foreground" />;
}

export function HealthStatus() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["health"],
    queryFn: api.health,
    refetchInterval: 15_000,
  });

  if (isLoading) {
    return (
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
        Backend kontrol ediliyor…
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="flex items-center gap-2 text-sm text-destructive">
        <CircleAlert className="h-4 w-4" aria-hidden />
        Backend'e ulaşılamıyor. Lütfen <code className="rounded bg-muted px-1">docker compose up</code> çalıştığından emin ol.
      </div>
    );
  }

  return (
    <dl className="grid gap-3 sm:grid-cols-3">
      <div className="flex items-center justify-between rounded-md border border-border px-3 py-2 text-sm">
        <dt className="text-muted-foreground">Genel</dt>
        <dd className="flex items-center gap-2 font-medium">
          <StatusIcon status={data.status === "ok" ? "ok" : "error"} />
          {labels[data.status] ?? data.status}
        </dd>
      </div>
      <div className="flex items-center justify-between rounded-md border border-border px-3 py-2 text-sm">
        <dt className="text-muted-foreground">Veritabanı</dt>
        <dd className="flex items-center gap-2 font-medium">
          <StatusIcon status={data.db} />
          {labels[data.db] ?? data.db}
        </dd>
      </div>
      <div className="flex items-center justify-between rounded-md border border-border px-3 py-2 text-sm">
        <dt className="text-muted-foreground">Groq</dt>
        <dd className="flex items-center gap-2 font-medium">
          <StatusIcon status={data.groq} />
          {labels[data.groq] ?? data.groq}
        </dd>
      </div>
    </dl>
  );
}
