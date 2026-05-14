import { Wallet } from "lucide-react";

export default function FinansPage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">
          Finans Merkezi
        </h1>
        <p className="text-muted-foreground">
          Gelir/gider analizi, nakit akisi ve kar marji hesaplari.
        </p>
      </header>
      <section className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-border bg-card/50 p-12 text-center">
        <Wallet className="h-10 w-10 text-muted-foreground" aria-hidden />
        <h2 className="text-lg font-medium">Yakinda</h2>
        <p className="max-w-md text-sm text-muted-foreground">
          Gelir/gider analizi, nakit akisi ve kar marji hesaplari.
        </p>
      </section>
    </div>
  );
}
