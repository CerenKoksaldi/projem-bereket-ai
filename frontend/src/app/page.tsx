import Link from "next/link";
import { ArrowRight, BarChart3, MessageSquareText, Radar } from "lucide-react";

const features = [
  {
    icon: BarChart3,
    title: "Ana Panel",
    desc: "Satış, sipariş ve Bereket Skoru — tek bakışta işletmenin nabzı.",
  },
  {
    icon: MessageSquareText,
    title: "Strateji Odası",
    desc: "İşletme verinizi bilen Sanal CEO ile gerçek zamanlı sohbet.",
  },
  {
    icon: Radar,
    title: "Rakip Radarı",
    desc: "Rakip fiyatları izle, pozisyonunu AI ile değerlendir.",
  },
];

export default function LandingPage() {
  return (
    <main className="min-h-screen bg-gradient-to-b from-background to-muted">
      <header className="container flex items-center justify-between py-6">
        <div className="flex items-center gap-2">
          <div className="h-8 w-8 rounded-lg bg-primary" aria-hidden />
          <span className="text-lg font-semibold tracking-tight">BereketAI</span>
        </div>
        <nav className="flex items-center gap-3 text-sm">
          <Link
            href="/uygulama"
            className="inline-flex items-center gap-1 rounded-md bg-primary px-4 py-2 font-medium text-primary-foreground transition hover:opacity-90"
          >
            Demo'yu aç <ArrowRight className="h-4 w-4" />
          </Link>
        </nav>
      </header>

      <section className="container py-20 text-center">
        <p className="mb-3 text-sm font-medium text-primary">v2 — Portfolio Rebuild</p>
        <h1 className="mx-auto max-w-3xl text-4xl font-semibold tracking-tight md:text-6xl">
          Türk KOBİ'leri için <span className="text-primary">Sanal E-Ticaret CEO'su</span>
        </h1>
        <p className="mx-auto mt-6 max-w-2xl text-lg text-muted-foreground">
          BereketAI; satış, stok, müşteri yorumu ve rakip hareketlerini analiz eder.
          Groq Llama destekli sanal CEO size her gün ne yapmanız gerektiğini söyler.
        </p>
        <div className="mt-10 flex items-center justify-center gap-3">
          <Link
            href="/uygulama"
            className="inline-flex items-center gap-2 rounded-md bg-primary px-6 py-3 font-medium text-primary-foreground transition hover:opacity-90"
          >
            Demo'yu aç <ArrowRight className="h-4 w-4" />
          </Link>
          <a
            href="#ozellikler"
            className="rounded-md border border-border px-6 py-3 font-medium transition hover:bg-muted"
          >
            Özellikleri gör
          </a>
        </div>
      </section>

      <section id="ozellikler" className="container grid gap-6 pb-24 md:grid-cols-3">
        {features.map(({ icon: Icon, title, desc }) => (
          <article
            key={title}
            className="rounded-xl border border-border bg-card p-6 shadow-sm transition hover:shadow-md"
          >
            <Icon className="mb-4 h-8 w-8 text-primary" aria-hidden />
            <h2 className="mb-2 text-xl font-semibold">{title}</h2>
            <p className="text-sm text-muted-foreground">{desc}</p>
          </article>
        ))}
      </section>

      <footer className="border-t border-border py-6">
        <div className="container text-center text-sm text-muted-foreground">
          Demo amaçlı portfolio uygulaması. Veri tohumlanmıştır. ·{" "}
          <a
            className="underline hover:text-foreground"
            href="https://github.com"
            target="_blank"
            rel="noreferrer"
          >
            Kaynak kod
          </a>
        </div>
      </footer>
    </main>
  );
}
