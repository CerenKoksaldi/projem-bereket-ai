import Link from "next/link";
import Image from "next/image";
import { Info } from "lucide-react";
import { AppSidebar } from "./_components/app-sidebar";
import { ProfileSwitcher } from "@/components/features/business-profile/profile-switcher";
import { PageStateProvider } from "@/contexts/page-state-context";

export default function AppShellLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen bg-muted/30">
      <aside
        aria-label="Birincil gezinme"
        className="hidden w-64 shrink-0 border-r border-border bg-card md:flex md:flex-col md:sticky md:top-0 md:h-screen md:overflow-y-auto"
      >
        <Link
          href="/uygulama"
          className="flex items-center border-b border-border p-4 hover:bg-muted/50"
        >
          <Image
            src="/logo.png"
            alt="BereketAI"
            width={180}
            height={60}
            priority
            className="object-contain"
          />
        </Link>
        <AppSidebar />
      </aside>

      <div className="flex flex-1 flex-col">
        <div className="flex items-center justify-between gap-2 border-b border-border bg-amber-50 px-6 py-2 text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-100">
          <div className="flex items-center gap-2">
            <Info className="h-4 w-4" aria-hidden />
            <span>
              Demo modu — veriler tohumlanmıştır, saatlik sıfırlanır.{" "}
              <Link href="/" className="underline hover:no-underline">
                Ana sayfa
              </Link>
            </span>
          </div>
          <ProfileSwitcher />
        </div>
        <main className="flex-1 px-6 py-8">
          <PageStateProvider>{children}</PageStateProvider>
        </main>
      </div>
    </div>
  );
}
