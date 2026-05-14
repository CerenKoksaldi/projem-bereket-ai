import Link from "next/link";
import {
  BarChart3,
  MessageSquareText,
  Radar,
  ShoppingCart,
  Package,
  Star,
  Boxes,
  Wallet,
  Info,
} from "lucide-react";

type NavItem = {
  href: string;
  label: string;
  icon: typeof BarChart3;
  status: "active" | "soon";
};

const nav: NavItem[] = [
  { href: "/uygulama", label: "Ana Panel", icon: BarChart3, status: "active" },
  { href: "/uygulama/strateji", label: "Strateji Odası", icon: MessageSquareText, status: "active" },
  { href: "/uygulama/rakip-radari", label: "Rakip Radarı", icon: Radar, status: "active" },
  { href: "/uygulama/siparis", label: "Sipariş Yönetimi", icon: ShoppingCart, status: "soon" },
  { href: "/uygulama/urunler", label: "Ürün Yönetimi", icon: Package, status: "soon" },
  { href: "/uygulama/yorumlar", label: "Müşteri Yorum Analizi", icon: Star, status: "soon" },
  { href: "/uygulama/stok", label: "Stok Asistanı", icon: Boxes, status: "soon" },
  { href: "/uygulama/finans", label: "Finans Merkezi", icon: Wallet, status: "soon" },
];

export default function AppShellLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen bg-muted/30">
      <aside
        aria-label="Birincil gezinme"
        className="hidden w-64 shrink-0 border-r border-border bg-card md:flex md:flex-col"
      >
        <Link
          href="/"
          className="flex items-center gap-2 border-b border-border px-6 py-5 hover:bg-muted/50"
        >
          <div className="h-7 w-7 rounded-md bg-primary" aria-hidden />
          <span className="font-semibold tracking-tight">BereketAI</span>
        </Link>
        <nav className="flex-1 overflow-y-auto py-3">
          {nav.map(({ href, label, icon: Icon, status }) => {
            const isSoon = status === "soon";
            const inner = (
              <>
                <span className="flex items-center gap-3">
                  <Icon className="h-4 w-4" aria-hidden />
                  {label}
                </span>
                {isSoon && (
                  <span className="rounded-full bg-muted px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
                    Yakında
                  </span>
                )}
              </>
            );

            if (isSoon) {
              return (
                <span
                  key={href}
                  aria-disabled="true"
                  className="mx-2 flex cursor-not-allowed items-center justify-between gap-3 rounded-md px-3 py-2 text-sm text-muted-foreground/60"
                >
                  {inner}
                </span>
              );
            }

            return (
              <Link
                key={href}
                href={href}
                className="mx-2 flex items-center justify-between gap-3 rounded-md px-3 py-2 text-sm transition hover:bg-muted focus-visible:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {inner}
              </Link>
            );
          })}
        </nav>
        <div className="border-t border-border px-6 py-4 text-xs text-muted-foreground">
          v2 · Portfolio Rebuild
        </div>
      </aside>

      <div className="flex flex-1 flex-col">
        <div className="flex items-center gap-2 border-b border-border bg-amber-50 px-6 py-2 text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-100">
          <Info className="h-4 w-4" aria-hidden />
          <span>
            Demo modu — veriler tohumlanmıştır, saatlik sıfırlanır.{" "}
            <Link href="/" className="underline hover:no-underline">
              Ana sayfa
            </Link>
          </span>
        </div>
        <main className="flex-1 px-6 py-8">{children}</main>
      </div>
    </div>
  );
}
