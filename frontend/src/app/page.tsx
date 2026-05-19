import Link from "next/link";
import Image from "next/image";
import {
  ArrowRight,
  BarChart3,
  MessageSquareText,
  Radar,
  Store,
  TrendingUp,
  Package,
} from "lucide-react";

const features = [
  {
    icon: BarChart3,
    title: "Ana Panel",
    desc: "Satış, sipariş ve Bereket Skoru — tek bakışta işletmenin nabzı.",
    href: "/uygulama",
  },
  {
    icon: MessageSquareText,
    title: "Strateji Odası",
    desc: "İşletme verinizi bilen sanal asistan ile gerçek zamanlı sohbet.",
    href: "/uygulama/strateji",
  },
  {
    icon: Radar,
    title: "Rakip Radarı",
    desc: "Rakip fiyatları izle, pozisyonunu AI ile değerlendir.",
    href: "/uygulama/rakip-radari",
  },
  {
    icon: Store,
    title: "Pazaryeri Optimizasyonu",
    desc: "Trendyol, Hepsiburada ve diğer platformlardaki listeleri AI ile optimize et.",
    href: "/uygulama/pazaryeri",
  },
  {
    icon: TrendingUp,
    title: "Öngörü Merkezi",
    desc: "Satış tahminleri ve emniyet stoku önerileriyle geleceği planla.",
    href: "/uygulama/ongoru",
  },
  {
    icon: Package,
    title: "Stok Asistanı",
    desc: "Kritik stok seviyelerini izle, kampanya dönemlerine hazırlan.",
    href: "/uygulama/stok",
  },
];

export default function LandingPage() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-zinc-50 px-4 py-8 dark:bg-zinc-950">
      {/* Hero */}
      <section className="flex flex-col items-center text-center">
        <Image
          src="/logo.png"
          alt="Bereket AI"
          width={280}
          height={90}
          priority
          className="mx-auto mb-3 object-contain"
        />
        <p className="mb-6 text-xl font-medium text-muted-foreground">
          KOBİ&apos;ler İçin{" "}
          <span className="text-primary">Akıllı Ticaret Asistanı</span>
        </p>
        <Link
          href="/uygulama"
          className="group mb-10 inline-flex items-center gap-2 rounded-md bg-primary px-8 py-4 text-lg font-semibold text-primary-foreground transition hover:opacity-90"
        >
          İleri
          <ArrowRight className="h-5 w-5 transition-transform duration-200 group-hover:translate-x-1" aria-hidden />
        </Link>
      </section>

      {/* Feature cards grid */}
      <section className="grid w-full max-w-5xl gap-6 md:grid-cols-3">
        {features.map(({ icon: Icon, title, desc, href }) => (
          <Link
            key={title}
            href={href}
            className="group rounded-xl border border-border bg-white p-8 shadow-sm transition-all duration-200 hover:-translate-y-1 hover:shadow-md dark:bg-zinc-900"
          >
            <Icon
              className="mb-4 h-8 w-8 text-primary transition-transform duration-200 group-hover:scale-110"
              aria-hidden
            />
            <h2 className="mb-2 text-xl font-semibold">{title}</h2>
            <p className="text-base text-muted-foreground">{desc}</p>
          </Link>
        ))}
      </section>
    </main>
  );
}
