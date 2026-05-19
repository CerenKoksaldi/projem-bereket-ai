import { Suspense } from "react";
import { SiparisClient } from "./_components/siparis-client";

export const dynamic = "force-dynamic";

export default function SiparisPage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">Sipariş Yönetimi</h1>
        <p className="text-sm text-muted-foreground">
          Siparişleri durum, tarih ve müşteriye göre filtrele; detayları incele.
        </p>
      </header>
      <Suspense>
        <SiparisClient />
      </Suspense>
    </div>
  );
}
