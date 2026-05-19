import { Suspense } from "react";
import { YorumlarClient } from "./_components/yorumlar-client";

export const dynamic = "force-dynamic";

export default function YorumlarPage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">Müşteri Yorum Analizi</h1>
        <p className="text-sm text-muted-foreground">
          Ürün değerlendirmelerini filtrele, duygu dağılımını gör ve yapay zekâ ile cevap taslağı al.
        </p>
      </header>
      <Suspense>
        <YorumlarClient />
      </Suspense>
    </div>
  );
}
