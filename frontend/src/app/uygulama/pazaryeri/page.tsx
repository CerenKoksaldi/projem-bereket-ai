import { PazaryeriClient } from "./_components/pazaryeri-client";

export const dynamic = "force-dynamic";

export default function PazaryeriPage() {
  return (
    <div className="space-y-6">
      <PazaryeriClient />
    </div>
  );
}
