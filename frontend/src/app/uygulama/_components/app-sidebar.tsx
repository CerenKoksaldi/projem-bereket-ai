"use client";

import Link from "next/link";
import Image from "next/image";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  MessageSquareText,
  Radar,
  Store,
  ShoppingCart,
  Package,
  Star,
  Boxes,
  Wallet,
  TrendingUp,
  Upload,
} from "lucide-react";
import { cn } from "@/lib/utils";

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
  { href: "/uygulama/pazaryeri", label: "Pazaryeri Optimizasyonu", icon: Store, status: "active" },
  { href: "/uygulama/siparis", label: "Sipariş Yönetimi", icon: ShoppingCart, status: "active" },
  { href: "/uygulama/urunler", label: "Ürün Yönetimi", icon: Package, status: "active" },
  { href: "/uygulama/yorumlar", label: "Müşteri Yorum Analizi", icon: Star, status: "active" },
  { href: "/uygulama/stok", label: "Stok Asistanı", icon: Boxes, status: "active" },
  { href: "/uygulama/finans", label: "Finans Merkezi", icon: Wallet, status: "active" },
  { href: "/uygulama/ongoru", label: "Öngörü Merkezi", icon: TrendingUp, status: "active" },
  { href: "/uygulama/veri-yukle", label: "Veri İçe Aktar", icon: Upload, status: "active" },
];

export function AppSidebar() {
  const pathname = usePathname();

  return (
    <nav className="flex-1 overflow-y-auto py-3">
      {nav.map(({ href, label, icon: Icon, status }) => {
        const isSoon = status === "soon";
        const isActive = !isSoon && pathname === href;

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
            aria-current={isActive ? "page" : undefined}
            className={cn(
              "mx-2 flex items-center justify-between gap-3 rounded-md px-3 py-2 text-sm transition",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              isActive
                ? "bg-primary/10 font-medium text-primary"
                : "hover:bg-muted focus-visible:bg-muted",
            )}
          >
            {inner}
          </Link>
        );
      })}
    </nav>
  );
}
