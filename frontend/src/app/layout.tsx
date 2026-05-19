import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "@/styles/globals.css";
import { Providers } from "./providers";

const inter = Inter({ subsets: ["latin", "latin-ext"], variable: "--font-inter" });

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: {
    default: "BereketAI — Sanal E-Ticaret CEO'su",
    template: "%s | BereketAI",
  },
  description:
    "AI destekli Türk KOBİ'leri için sanal e-ticaret CEO'su. Stok, fiyat, müşteri ve strateji yönetimini tek yerden yönetin.",
  openGraph: {
    title: "BereketAI — Sanal E-Ticaret CEO'su",
    description:
      "AI destekli Türk KOBİ'leri için sanal e-ticaret CEO'su. Stok, fiyat, müşteri ve strateji yönetimini tek yerden yönetin.",
    type: "website",
    locale: "tr_TR",
    images: [{ url: "/og.png", width: 1200, height: 630, alt: "BereketAI" }],
  },
  twitter: {
    card: "summary_large_image",
    title: "BereketAI — Sanal E-Ticaret CEO'su",
    description: "AI destekli e-ticaret asistanı.",
    images: ["/og.png"],
  },
  icons: { icon: "/favicon.svg" },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="tr" suppressHydrationWarning>
      <body className={`${inter.variable} font-sans`} suppressHydrationWarning>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
