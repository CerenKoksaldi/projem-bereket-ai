import { Star } from "lucide-react";

export default function YorumlarPage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">
          Musteri Yorum Analizi
        </h1>
        <p className="text-muted-foreground">
          Urun degerlendirmelerini analiz et, duygu skoru ve oneri al.
        </p>
      </header>
      <section className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-border bg-card/50 p-12 text-center">
        <Star className="h-10 w-10 text-muted-foreground" aria-hidden />
        <h2 className="text-lg font-medium">Yakinda</h2>
        <p className="max-w-md text-sm text-muted-foreground">
          Urun degerlendirmelerini analiz et, duygu skoru ve oneri al.
        </p>
      </section>
    </div>
  );
}
